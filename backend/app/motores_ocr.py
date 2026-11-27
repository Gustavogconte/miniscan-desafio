"""Os dois motores de leitura da API, com a mesma saída: caixas de 4 pontos e textos.

- ``indra`` (o padrão): Indra OCR 1.2.0, da Datalab, com o detector de linhas, o leitor
  latino e o classificador de orientação da página (``app.modelos_indra``). O leitor só
  escolhe letras do português, algarismos e símbolos comuns: as outras classes do
  vocabulário (1.697, com cirílico, grego e comandos LaTeX) saem dos logits antes da
  decodificação, e uma letra como "ò" vira a segunda opção do próprio modelo.
- ``paddle`` (a reserva): PaddleOCR PP-OCRv5 latino, via RapidOCR, o motor anterior.

Os dois rodam no onnxruntime, sem PyTorch e sem binários externos.
"""

import logging
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)

MOTORES = ("indra", "paddle")
# Letras que o português usa além do ASCII; o ü fica por causa da grafia anterior a 2009.
LETRAS_PORTUGUES = set("áàâãéêíóôõúçüÁÀÂÃÉÊÍÓÔÕÚÇÜ")
SIMBOLOS_COMUNS = set("ºª°§€£¢©®±×÷µ¹²³½¼¾“”‘’«»–—•…·¶")


@dataclass(frozen=True)
class LeituraBruta:
    """O que o motor leu, antes de agrupar as linhas: uma caixa e um texto por trecho."""

    caixas: list[np.ndarray]  # 4x2, (x, y) na página lida, a partir do canto superior esquerdo
    textos: list[str]
    altura_pagina: float  # da página em pé (o Indra pode girar a página antes de ler)


def classe_permitida(simbolo: str) -> bool:
    """Se o leitor pode escrever este símbolo do vocabulário do Indra."""
    if simbolo == " ":
        return True
    if len(simbolo) != 1:
        return False  # comandos LaTeX do leitor de fórmulas
    return 0x21 <= ord(simbolo) <= 0x7E or simbolo in LETRAS_PORTUGUES or simbolo in SIMBOLOS_COMUNS


class SessaoComAlfabeto:
    """A sessão do leitor do Indra, com as classes fora do alfabeto em -1e4 nos logits.

    O leitor termina nos logits, e o Indra calcula a confiança e a leitura gulosa a partir
    deles; aqui a máscara é somada no lugar e o ``argmax`` é refeito, então a leitura
    escolhe a melhor classe permitida. Tem a mesma interface da sessão do onnxruntime.
    """

    def __init__(self, sessao, permitidas: np.ndarray):
        self._sessao = sessao
        self._vies = np.where(permitidas, 0.0, -1e4).astype(np.float32)

    def run(self, nomes, entrada, opcoes_execucao=None):
        saidas = dict(zip(nomes, self._sessao.run(nomes, entrada, opcoes_execucao), strict=True))
        logits = saidas["logits"]
        if not logits.flags.writeable:
            logits = saidas["logits"] = logits.copy()
        logits += self._vies
        saidas["ids"] = logits.argmax(-1).astype(saidas["ids"].dtype)
        return [saidas[nome] for nome in nomes]

    def __getattr__(self, nome):
        return getattr(self._sessao, nome)


def _imagem_de_aquecimento() -> np.ndarray:
    imagem = np.full((160, 900, 3), 255, np.uint8)
    cv2.putText(imagem, "MiniScan 2026", (30, 105), cv2.FONT_HERSHEY_SIMPLEX, 2.2, (0, 0, 0), 5)
    return imagem


class MotorIndra:
    nome = "indra"

    def __init__(self, threads: int):
        from indra_ocr import OrtOCR

        from app.modelos_indra import PASTA_MODELOS, modelos_presentes

        if not modelos_presentes():
            raise FileNotFoundError(
                f"Modelos do Indra ausentes em {PASTA_MODELOS}: rode python -m app.modelos_indra"
            )
        # threads=0: o onnxruntime usa uma thread por núcleo da máquina.
        self._ocr = OrtOCR(PASTA_MODELOS, threads=threads, math=False)
        permitidas = np.array([True] + [classe_permitida(c) for c in self._ocr.vocab.chars])
        self._ocr.rec = SessaoComAlfabeto(self._ocr.rec, permitidas)

    def __call__(self, imagem: np.ndarray) -> LeituraBruta:
        cinza = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY) if imagem.ndim == 3 else imagem
        pagina = self._ocr(cinza)
        caixas, textos = [], []
        # A ordem de leitura do Indra não importa (agrupar_em_linhas reordena), mas decide
        # empates; por topo e esquerda, o motor nativo do APK chega na mesma ordem.
        for linha in sorted(pagina.lines, key=lambda ln: (ln.box[1], ln.box[0])):
            if not linha.text.strip():
                continue  # linha abaixo da confiança mínima do Indra: só a caixa, sem texto
            x0, y0, x1, y1 = (float(v) for v in linha.box)
            caixas.append(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], np.float32))
            textos.append(linha.text)
        girada = pagina.rotation in (90, 270)
        altura = float(cinza.shape[1] if girada else cinza.shape[0])
        return LeituraBruta(caixas=caixas, textos=textos, altura_pagina=altura)


class MotorPaddle:
    nome = "paddle"

    def __init__(self, threads: int):
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR

        parametros = {
            "Global.log_level": "error",
            # Páginas já chegam retificadas e em pé: o classificador de orientação de
            # linha só custaria tempo.
            "Global.use_cls": False,
            "Det.ocr_version": OCRVersion.PPOCRV5,
            "Det.model_type": ModelType.MOBILE,
            "Rec.ocr_version": OCRVersion.PPOCRV5,
            "Rec.model_type": ModelType.MOBILE,
            "Rec.lang_type": LangRec.LATIN,
        }
        if threads:
            parametros["EngineConfig.onnxruntime.intra_op_num_threads"] = threads
            parametros["EngineConfig.onnxruntime.inter_op_num_threads"] = 1
        self._motor = RapidOCR(params=parametros)

    def __call__(self, imagem: np.ndarray) -> LeituraBruta:
        if imagem.ndim == 2:
            imagem = cv2.cvtColor(imagem, cv2.COLOR_GRAY2BGR)
        resultado = self._motor(imagem)
        if resultado.boxes is None or resultado.txts is None:
            return LeituraBruta(caixas=[], textos=[], altura_pagina=float(imagem.shape[0]))
        caixas = [np.asarray(caixa, np.float32).reshape(-1, 2) for caixa in resultado.boxes]
        return LeituraBruta(
            caixas=caixas, textos=list(resultado.txts), altura_pagina=float(imagem.shape[0])
        )


def criar_motor(nome: str, threads: int):
    """O motor pedido, já carregado e testado com uma leitura de aquecimento.

    A leitura força a carga dos modelos agora (o RapidOCR só baixa e carrega os dele na
    primeira leitura): no build do Docker eles ficam na imagem, e o /saude só diz
    "disponível" se o OCR funciona mesmo.
    """
    if nome not in MOTORES:
        raise ValueError(f"Motor de OCR desconhecido: {nome!r} (use {' ou '.join(MOTORES)})")
    motor = MotorIndra(threads) if nome == "indra" else MotorPaddle(threads)
    if not any(texto.strip() for texto in motor(_imagem_de_aquecimento()).textos):
        raise RuntimeError(f"O motor {nome} não reconheceu o texto de aquecimento")
    return motor
