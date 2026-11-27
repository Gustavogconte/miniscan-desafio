"""Extração de texto da página: o motor de leitura e o que vem antes e depois dele.

O motor padrão é o Indra OCR 1.2.0, da Datalab; o PaddleOCR PP-OCRv5 latino fica de
reserva (``MINISCAN_MOTOR_OCR``, ver ``app.motores_ocr``). Os dois leem o português com
acentos e rodam no onnxruntime, sem binários instalados no sistema e sem PyTorch.

A leitura de uma página (``ler_pagina``) tem quatro passos:

1. a página retificada é aplanada (``app.visao.aplanar``): as linhas ficam horizontais
   mesmo com a folha curvada;
2. o motor devolve as caixas e os textos;
3. ``agrupar_em_linhas`` põe as caixas na ordem natural de leitura, uma linha por linha
   impressa (no lugar do modelo de ordem do Indra, que embaralhou parágrafos em testes);
4. a correção cautelosa de acentos (``app.ortografia``) e a sugestão do título.

A comparação dos motores e de cada passo está em docs/avaliacao-ocr.md.
"""

import logging
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass

import cv2
import numpy as np

from app.config import configuracoes
from app.motores_ocr import LeituraBruta, criar_motor
from app.ortografia import corrigir_acentos, vocabulario
from app.visao.aplanar import aplanar_pagina

logger = logging.getLogger(__name__)

IDIOMA_OCR = "latin"  # os dois motores usam o leitor latino: português, espanhol, inglês...
# Duas caixas estão na mesma linha quando o centro vertical difere menos que
# esta fração da altura mediana das caixas.
TOLERANCIA_LINHA = 0.5
# Inclinação máxima (rad, ~10°) desfeita antes de agrupar as linhas. Acima disso não é
# página torta, é página de lado, e girar as caixas não ajudaria.
INCLINACAO_MAXIMA = 0.17
# Depois de uma falha ao carregar o OCR, espera este tempo antes de tentar de novo,
# em vez de recarregar o modelo a cada /saude ou /extrair-ocr.
ESPERA_APOS_FALHA_S = 60
# Sugestão de nome do documento: o título fica na metade de cima da página e tem letra
# pelo menos 25% maior que a mediana das linhas. Sem destaque, vale a primeira linha
# com palavras. O nome sugerido tem no máximo 60 caracteres.
FRACAO_TOPO_TITULO = 0.5
DESTAQUE_TITULO = 1.25
TAMANHO_MAXIMO_TITULO = 60
PONTUACAO_NAS_PONTAS = " .,;:-–—|•*_/\\"


@dataclass(frozen=True)
class Linha:
    """Uma linha de texto da página, na ordem de leitura."""

    texto: str
    # Centro vertical na página (pixels), antes de desfazer a inclinação.
    centro_y: float
    # Altura mediana das caixas da linha: o tamanho da letra.
    altura: float


@dataclass(frozen=True)
class LeituraOcr:
    texto: str
    # Sugestão de nome para o documento ("" se nenhuma linha servir).
    titulo: str


class OcrIndisponivelError(RuntimeError):
    """O motor de OCR não pôde ser carregado (modelos ausentes ou falha no onnxruntime)."""


class MotorOcr:
    """Singleton: os modelos ONNX são carregados uma única vez por processo.

    Há duas travas. A de carga garante que o modelo seja carregado uma vez só. A de
    leitura serializa o OCR, porque o FastAPI executa rotas síncronas em várias threads
    e o OCR já usa todos os núcleos da CPU sozinho. Separadas, o /saude não fica
    esperando atrás de um lote de páginas.
    """

    _instancia = None
    # Momento da última carga que falhou (time.monotonic), ou None se nunca falhou. Não
    # pode começar em 0: o relógio monotônico conta desde o boot da máquina, e uma API
    # que sobe logo depois de um reinício da VPS recusaria o OCR no primeiro minuto.
    _ultima_falha: float | None = None
    _trava_carga = threading.Lock()
    _trava_leitura = threading.Lock()

    @classmethod
    def carregado(cls) -> bool:
        return cls._instancia is not None

    @classmethod
    def obter(cls):
        if cls._instancia is not None:
            return cls._instancia
        with cls._trava_carga:
            if cls._instancia is None:
                falhou_ha_pouco = (
                    cls._ultima_falha is not None
                    and time.monotonic() - cls._ultima_falha < ESPERA_APOS_FALHA_S
                )
                if falhou_ha_pouco:
                    raise OcrIndisponivelError("A leitura do texto está indisponível agora.")
                try:
                    cls._instancia = cls._carregar()
                except OcrIndisponivelError:
                    cls._ultima_falha = time.monotonic()
                    raise
            return cls._instancia

    @staticmethod
    def _carregar():
        try:
            motor = criar_motor(configuracoes.motor_ocr, configuracoes.threads_onnx)
            # A lista de palavras da correção de acentos também carrega agora, e não na
            # primeira página lida.
            vocabulario()
            return motor
        except Exception as erro:
            # O detalhe fica no log; o cliente recebe uma mensagem genérica.
            logger.exception("Falha ao carregar o OCR")
            raise OcrIndisponivelError("A leitura do texto está indisponível agora.") from erro

    @classmethod
    def ler(cls, imagem: np.ndarray) -> LeituraBruta:
        motor = cls.obter()
        with cls._trava_leitura:
            return motor(imagem)


def ocr_disponivel() -> bool:
    """Não espera nenhuma leitura em andamento; tenta carregar só se ainda não carregou."""
    if MotorOcr.carregado():
        return True
    try:
        MotorOcr.obter()
        return True
    except OcrIndisponivelError:
        return False


def _desfazer_inclinacao(pontos: list[np.ndarray]) -> list[np.ndarray]:
    """Gira as caixas pela inclinação mediana do texto, para as linhas ficarem horizontais.

    Numa página torta só 2°, duas colunas de uma tabela a ~1200 px uma da outra ficam
    com mais de meia linha de diferença de altura, e o valor ia para a linha de baixo.
    """
    angulos = [np.arctan2(p[1, 1] - p[0, 1], p[1, 0] - p[0, 0]) for p in pontos if len(p) >= 2]
    if not angulos:
        return pontos
    angulo = float(np.clip(np.median(angulos), -INCLINACAO_MAXIMA, INCLINACAO_MAXIMA))
    if abs(angulo) < 1e-3:
        return pontos
    cosseno, seno = np.cos(angulo), np.sin(angulo)
    giro = np.array([[cosseno, -seno], [seno, cosseno]], dtype=np.float32)
    return [p @ giro for p in pontos]


def agrupar_em_linhas(caixas: Sequence[np.ndarray], textos: Sequence[str]) -> list[Linha]:
    """Linhas na ordem natural de leitura: de cima para baixo, da esquerda para a direita.

    O detector devolve caixas soltas. Depois de desfazer a inclinação da página, caixas
    com centro vertical próximo formam uma linha; dentro da linha, a ordem é pela
    borda esquerda. As caixas do Indra são retas (sem giro): numa página torta, a de uma
    linha comprida fica mais alta que a letra e a tolerância engole a linha vizinha. Por
    isso a página chega aplanada (``app.visao.aplanar``), com as linhas horizontais.
    """
    if not textos:
        return []
    originais = [np.asarray(caixa, dtype=np.float32).reshape(-1, 2) for caixa in caixas]
    pontos = _desfazer_inclinacao(originais)
    itens = [
        {
            "texto": texto.strip(),
            "esquerda": float(p[:, 0].min()),
            "centro_y": float(p[:, 1].mean()),
            "centro_y_pagina": float(o[:, 1].mean()),
            "altura": float(p[:, 1].max() - p[:, 1].min()),
        }
        for p, o, texto in zip(pontos, originais, textos, strict=True)
        if texto.strip()
    ]
    if not itens:
        return []
    tolerancia = TOLERANCIA_LINHA * float(np.median([item["altura"] for item in itens]))

    grupos: list[list[dict]] = []
    for item in sorted(itens, key=lambda i: i["centro_y"]):
        grupo_atual = grupos[-1] if grupos else None
        if grupo_atual is not None:
            centro_grupo = float(np.mean([i["centro_y"] for i in grupo_atual]))
            if abs(item["centro_y"] - centro_grupo) <= tolerancia:
                grupo_atual.append(item)
                continue
        grupos.append([item])

    return [
        Linha(
            texto=" ".join(i["texto"] for i in sorted(grupo, key=lambda i: i["esquerda"])),
            centro_y=float(np.mean([i["centro_y_pagina"] for i in grupo])),
            altura=float(np.median([i["altura"] for i in grupo])),
        )
        for grupo in grupos
    ]


def ordenar_em_linhas(caixas: Sequence[np.ndarray], textos: Sequence[str]) -> str:
    """O texto da página, uma linha por linha impressa, na ordem natural de leitura."""
    return "\n".join(linha.texto for linha in agrupar_em_linhas(caixas, textos))


def _so_palavras(texto: str) -> str:
    """Tira da linha os pedaços sem letra: "RECIBO Nº 0001234" fica "RECIBO Nº"."""
    pedacos = []
    for pedaco in texto.split():
        if any(caractere.isalpha() for caractere in pedaco):
            pedacos.append(pedaco)
    return " ".join(pedacos)


def _tem_palavras(texto: str) -> bool:
    """Ao menos 4 letras, e mais letras que números e símbolos (descarta datas e códigos)."""
    letras = sum(caractere.isalpha() for caractere in texto)
    visiveis = sum(not caractere.isspace() for caractere in texto)
    return letras >= 4 and letras >= 0.6 * visiveis


def _encurtar(texto: str) -> str:
    texto = " ".join(texto.split()).strip(PONTUACAO_NAS_PONTAS)
    if len(texto) > TAMANHO_MAXIMO_TITULO:
        corte = texto[: TAMANHO_MAXIMO_TITULO + 1]
        texto = corte.rsplit(" ", 1)[0] if " " in corte else corte[:TAMANHO_MAXIMO_TITULO]
    return texto.strip(PONTUACAO_NAS_PONTAS)


def sugerir_titulo(linhas: Sequence[Linha], altura_pagina: float) -> str:
    """Nome para o documento a partir das linhas da primeira página.

    Título costuma ter letra maior: vence a linha de letra mais alta na metade de cima
    da página, desde que se destaque das outras. Numa página de letra toda igual (uma
    carta, um recibo), fica a primeira linha com palavras, que costuma ser o cabeçalho.
    """
    candidatas = []
    for linha in linhas:
        na_metade_de_cima = linha.centro_y <= FRACAO_TOPO_TITULO * altura_pagina
        if na_metade_de_cima and _tem_palavras(_so_palavras(linha.texto)):
            candidatas.append(linha)
    if len(candidatas) == 0:
        return ""

    mediana = float(np.median([linha.altura for linha in linhas]))
    destacadas = []
    for linha in candidatas:
        if linha.altura >= DESTAQUE_TITULO * mediana:
            destacadas.append(linha)

    escolhida = candidatas[0]
    if len(destacadas) > 0:
        # Num título de duas linhas, a altura muda um pouco (acento, cedilha): vale a
        # primeira linha com pelo menos 90% da letra maior, e não só a maior de todas.
        maior = max(linha.altura for linha in destacadas)
        for linha in destacadas:
            if linha.altura >= 0.9 * maior:
                escolhida = linha
                break
    return _encurtar(_so_palavras(escolhida.texto))


def ler_pagina(imagem: np.ndarray, *, aplanar: bool = True, corrigir: bool = True) -> LeituraOcr:
    """Lê o texto da página retificada ORIGINAL (sem filtro) e sugere um nome.

    Os leitores dos dois motores usam os gradientes suaves (anti-aliasing) das bordas das
    letras, e a binarização do filtro P&B destrói esses gradientes: com texto pequeno, ler
    a versão P&B derrubava a acurácia do PP-OCRv5 de ~99% para ~35%. Então o P&B fica só
    para a tela e o PDF. ``aplanar`` e ``corrigir`` desligam o aplanamento da página e a
    correção de acentos, para a avaliação medir o efeito de cada um.
    """
    if imagem.ndim == 2:
        imagem = cv2.cvtColor(imagem, cv2.COLOR_GRAY2BGR)
    try:
        pagina = aplanar_pagina(imagem) if aplanar else imagem
        leitura = MotorOcr.ler(pagina)
    except OcrIndisponivelError:
        raise
    except Exception as erro:
        logger.exception("Falha ao executar o OCR")
        raise OcrIndisponivelError("Não foi possível ler o texto desta página.") from erro
    linhas = agrupar_em_linhas(leitura.caixas, leitura.textos)
    if corrigir:
        linhas = [
            Linha(texto=corrigir_acentos(linha.texto), centro_y=linha.centro_y, altura=linha.altura)
            for linha in linhas
        ]
    return LeituraOcr(
        texto="\n".join(linha.texto for linha in linhas),
        titulo=sugerir_titulo(linhas, leitura.altura_pagina),
    )


def extrair_texto_ocr(imagem: np.ndarray) -> str:
    """Só o texto da página (ver ``ler_pagina``)."""
    return ler_pagina(imagem).texto
