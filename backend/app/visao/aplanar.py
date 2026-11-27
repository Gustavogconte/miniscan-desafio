"""Aplanamento da página retificada antes da leitura do texto.

A homografia de 4 cantos (``perspectiva.py``) endireita a folha plana. Com a folha
curvada, ou com um canto um pouco fora, as linhas saem inclinadas, e a inclinação muda de
cima para baixo: numa foto real de edital, 1,9° no alto e 0,7° embaixo. Os dois motores de
OCR sofrem com isso. O Indra endireita a página com um ângulo só e recorta cada linha num
retângulo reto, então o fim das linhas mais tortas sai cortado; o ``agrupar_em_linhas``
também desfaz uma inclinação só, e junta linhas vizinhas.

Aqui a página é dividida em faixas horizontais. Em cada faixa, a inclinação é o ângulo que
deixa o perfil horizontal da tinta mais nítido (a soma dos quadrados do perfil, depois de
cisalhar a faixa por esse ângulo). Os ângulos viram uma curva por altura, e cada linha da
imagem é desinclinada pelo seu ângulo, num cisalhamento vertical que varia com a altura
(um só ``cv2.remap``). Uma página plana sai igual, sem cópia. Medido em duas fotos reais
com gabarito: o erro por caractere do PP-OCRv5 caiu de 1,96% para 0,14% e o do Indra de
4,4% para 1,8% (docs/avaliacao-ocr.md); nas páginas planas, nada mudou.

Só a leitura do texto usa a página aplanada; a imagem que a pessoa vê fica como está.
"""

import cv2
import numpy as np

FAIXAS = 6
INCLINACAO_MAXIMA_GRAUS = 3.0
PASSO_GRAUS = 0.1
ANGULOS = np.radians(
    np.arange(-INCLINACAO_MAXIMA_GRAUS, INCLINACAO_MAXIMA_GRAUS + PASSO_GRAUS / 2, PASSO_GRAUS)
)
# Largura da faixa na medida da inclinação: a 800 px, 0,1° move a ponta da linha 0,7 px.
LARGURA_MEDIDA = 800
# Abaixo disto em todas as faixas, a página já está plana e volta como veio.
INCLINACAO_DESPREZIVEL = np.radians(0.05)
# Faixa com menos tinta que isto (fração média) não tem texto para medir.
TINTA_MINIMA = 0.01
# O papel é o máximo do brilho numa janela desta largura (px), e a diferença de brilho que
# conta como tinta cheia é esta (0-255).
JANELA_PAPEL = 15
CONTRASTE_TINTA = 60.0
# Página menor que isto (px no lado menor) não tem linhas para medir.
LADO_MINIMO = 200


def mapa_de_tinta(cinza: np.ndarray) -> np.ndarray:
    """Quanto cada pixel é tinta (letra escura sobre papel claro), de 0 a 1."""
    papel = cv2.dilate(cinza, np.ones((JANELA_PAPEL, JANELA_PAPEL), np.uint8))
    return np.clip((papel.astype(np.float32) - cinza) / CONTRASTE_TINTA, 0, 1)


def inclinacao_da_faixa(tinta: np.ndarray) -> float:
    """A inclinação das linhas da faixa, em radianos (positivo: a linha desce para a direita)."""
    altura, largura = tinta.shape
    escala = LARGURA_MEDIDA / largura
    pequena = cv2.resize(
        tinta, (LARGURA_MEDIDA, max(8, int(altura * escala))), interpolation=cv2.INTER_AREA
    )
    ph, pw = pequena.shape
    melhor, nitidez = 0.0, -1.0
    for angulo in ANGULOS:
        t = float(np.tan(angulo))
        # Cada coluna sobe ou desce pela inclinação; com a inclinação certa, as linhas do
        # texto viram picos estreitos no perfil, e a soma dos quadrados é a maior.
        cisalhamento = np.float32([[1, 0, 0], [t, 1, -t * pw / 2]])
        cisalhada = cv2.warpAffine(
            pequena, cisalhamento, (pw, ph), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
        )
        # Somas em float64: em float32 a ordem das somas mudaria o resultado, e o motor
        # nativo do APK precisa escolher o mesmo ângulo.
        perfil = cisalhada.sum(axis=1, dtype=np.float64)
        valor = float((perfil**2).sum())
        if valor > nitidez:
            melhor, nitidez = float(angulo), valor
    return melhor


def inclinacoes_por_faixa(cinza: np.ndarray) -> tuple[list[float], list[float]]:
    """O centro vertical (px) e a inclinação (radianos) de cada faixa com texto."""
    tinta = mapa_de_tinta(cinza)
    altura, largura = cinza.shape
    passo = altura / FAIXAS
    centros, angulos = [], []
    for i in range(FAIXAS):
        # Faixas com sobreposição de 1/4 para cada lado; as margens laterais ficam de fora.
        y0, y1 = int(max(0, (i - 0.25) * passo)), int(min(altura, (i + 1.25) * passo))
        faixa = tinta[y0:y1, int(0.05 * largura) : int(0.95 * largura)]
        if faixa.size == 0 or faixa.mean() < TINTA_MINIMA:
            continue
        centros.append((y0 + y1) / 2)
        angulos.append(inclinacao_da_faixa(faixa))
    return centros, angulos


def aplanar_pagina(imagem: np.ndarray) -> np.ndarray:
    """A página com as linhas horizontais em toda a altura (a mesma imagem, se já for plana)."""
    altura, largura = imagem.shape[:2]
    if min(altura, largura) < LADO_MINIMO:
        return imagem
    cinza = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY) if imagem.ndim == 3 else imagem
    centros, angulos = inclinacoes_por_faixa(cinza)
    if not angulos or max(abs(a) for a in angulos) < INCLINACAO_DESPREZIVEL:
        return imagem
    # A inclinação de cada linha da imagem, interpolada entre os centros das faixas (fora
    # deles, vale a da faixa mais próxima).
    por_linha = np.interp(np.arange(altura, dtype=np.float32), centros, angulos)
    mapa_x, mapa_y = np.meshgrid(
        np.arange(largura, dtype=np.float32), np.arange(altura, dtype=np.float32)
    )
    mapa_y += (mapa_x - largura / 2) * np.tan(por_linha).astype(np.float32)[:, None]
    return cv2.remap(imagem, mapa_x, mapa_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
