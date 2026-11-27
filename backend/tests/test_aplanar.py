"""Aplanamento da página: as linhas ficam horizontais mesmo com a folha curvada."""

import cv2
import numpy as np
import pytest

from app.ocr import ler_pagina, ocr_disponivel
from app.visao.aplanar import aplanar_pagina, inclinacoes_por_faixa

LINHAS = [
    "PREFEITURA MUNICIPAL DE TESTE",
    "Os documentos apresentados deverao estar",
    "em plena validade na data da entrega",
    "e serao conferidos pela comissao",
    "Caso algum documento nao tenha prazo",
    "sera considerado valido por sessenta dias",
    "contados da data de emissao do mesmo",
    "A comissao divulgara o resultado final",
]


def pagina_com_texto(largura: int = 1600, altura: int = 2200) -> np.ndarray:
    pagina = np.full((altura, largura, 3), 245, np.uint8)
    passo = (altura - 300) // len(LINHAS)
    for i, linha in enumerate(LINHAS):
        cv2.putText(
            pagina, linha, (90, 220 + i * passo), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (30, 30, 30), 3
        )
    return pagina


def curvar(pagina: np.ndarray, graus_no_alto: float, graus_embaixo: float) -> np.ndarray:
    """Inclina cada linha da página por um ângulo que muda do alto para baixo, como a folha
    curvada fotografada (positivo: a linha desce para a direita)."""
    altura, largura = pagina.shape[:2]
    angulos = np.radians(np.linspace(graus_no_alto, graus_embaixo, altura)).astype(np.float32)
    mapa_x, mapa_y = np.meshgrid(
        np.arange(largura, dtype=np.float32), np.arange(altura, dtype=np.float32)
    )
    mapa_y -= (mapa_x - largura / 2) * np.tan(angulos)[:, None]
    return cv2.remap(pagina, mapa_x, mapa_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def graus(cinza: np.ndarray) -> list[float]:
    return [float(np.degrees(a)) for a in inclinacoes_por_faixa(cinza)[1]]


def test_mede_a_inclinacao_de_cada_faixa():
    curvada = curvar(pagina_com_texto(), -2.0, -0.6)
    medidos = graus(cv2.cvtColor(curvada, cv2.COLOR_BGR2GRAY))
    assert medidos[0] == pytest.approx(-1.8, abs=0.35)
    assert medidos[-1] == pytest.approx(-0.7, abs=0.35)
    assert medidos[0] < medidos[-1]  # mais torta no alto, como na folha curvada


def test_aplanar_deixa_as_linhas_horizontais():
    aplanada = aplanar_pagina(curvar(pagina_com_texto(), -2.0, -0.6))
    assert max(abs(a) for a in graus(cv2.cvtColor(aplanada, cv2.COLOR_BGR2GRAY))) <= 0.2


def test_pagina_plana_volta_igual_sem_copia():
    pagina = pagina_com_texto()
    assert aplanar_pagina(pagina) is pagina


def test_pagina_sem_texto_ou_pequena_volta_igual():
    branca = np.full((1200, 900, 3), 250, np.uint8)
    assert aplanar_pagina(branca) is branca
    pequena = np.full((120, 400, 3), 250, np.uint8)
    assert aplanar_pagina(pequena) is pequena


def test_aceita_imagem_em_tons_de_cinza():
    curvada = cv2.cvtColor(curvar(pagina_com_texto(), 1.5, 1.5), cv2.COLOR_BGR2GRAY)
    aplanada = aplanar_pagina(curvada)
    assert aplanada.shape == curvada.shape
    assert max(abs(a) for a in graus(aplanada)) <= 0.2


@pytest.mark.skipif(not ocr_disponivel(), reason="Modelos de OCR indisponíveis")
def test_ler_pagina_curvada_mantem_a_ordem_das_linhas():
    leitura = ler_pagina(curvar(pagina_com_texto(), -2.0, -0.6))
    lidas = [linha.upper() for linha in leitura.texto.splitlines()]
    assert len(lidas) == len(LINHAS)
    for esperada, lida in zip(LINHAS, lidas, strict=True):
        assert esperada.split()[0].upper() in lida
