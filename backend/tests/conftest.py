"""Fotos sintéticas de documento para os testes, sem depender de arquivos externos."""

import os

import cv2
import numpy as np
import pytest


@pytest.fixture(autouse=True)
def sem_supabase_real(monkeypatch):
    """Nenhum teste chega no Supabase de verdade, nem com o .env carregado no ambiente.

    A rota /documentos gravaria no bucket público e no histórico real. Os testes que
    precisam de persistência usam um repositório falso (dependency_overrides).
    """
    from app import contas, rotas, rotas_contas
    from app.config import Configuracoes

    for nome in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setattr(rotas, "configuracoes", Configuracoes())
    monkeypatch.setattr(rotas_contas, "configuracoes", Configuracoes())

    def supabase_proibido():
        pytest.fail("um teste tentou usar o Supabase real")

    monkeypatch.setattr(rotas, "_repositorio_supabase", supabase_proibido)
    monkeypatch.setattr(rotas_contas, "_contas_supabase", supabase_proibido)
    # Contagem de senhas erradas e cache de sessões novos em cada teste.
    monkeypatch.setattr(contas, "limitador_entrada", contas.LimitadorDeTentativas())
    monkeypatch.setattr(contas, "cache_sessoes", contas.CacheDeSessoes())


USUARIO_TESTE_ID = "00000000-0000-4000-8000-000000000001"


@pytest.fixture(autouse=True)
def sessao_de_teste(monkeypatch):
    """As rotas que exigem sessão recebem uma conta de teste, sem token nem Supabase.

    O middleware ExigeSessao chama ``rotas_contas.autenticar``; aqui ela devolve a
    conta de teste para qualquer requisição. Os testes do próprio login
    (test_contas.py) desfazem esta troca com a fixture ``login_de_verdade``.
    """
    from app import rotas_contas
    from app.contas import VERSAO_TERMOS, Usuario

    usuario = Usuario(
        id=USUARIO_TESTE_ID,
        nome="Pessoa de Teste",
        email="teste@miniscan.dev",
        termos_versao=VERSAO_TERMOS,
    )
    monkeypatch.setattr(rotas_contas, "autenticar", lambda _token: usuario)
    return usuario


def pytest_collection_modifyitems(config, items):
    """No CI, OCR ou modelo de cantos indisponível é falha, e não teste pulado em silêncio."""
    if not os.getenv("CI"):
        return
    from app.ocr import ocr_disponivel
    from app.visao.docaligner import docaligner_disponivel

    if not ocr_disponivel():
        raise pytest.UsageError("OCR indisponível no CI: os testes de OCR seriam pulados.")
    if not docaligner_disponivel():
        raise pytest.UsageError(
            "Modelo de cantos indisponível no CI: o híbrido seria testado só com o OpenCV."
        )


LARGURA_FOTO = 900
ALTURA_FOTO = 1200

# Folha inclinada dentro da foto (pixels), na ordem sup. esq., sup. dir., inf. dir., inf. esq.
CANTOS_FOLHA = np.array([[150, 170], [760, 220], [800, 1050], [110, 1000]], dtype=np.float32)
CANTOS_FOLHA_NORMALIZADOS = CANTOS_FOLHA / np.array(
    [LARGURA_FOTO - 1, ALTURA_FOTO - 1], dtype=np.float32
)

LINHAS_TEXTO = ["MINISCAN", "VISAO COMPUTACIONAL", "DOCUMENTO DE TESTE"]


def _pagina_plana() -> np.ndarray:
    """Folha A4 vista de frente, com texto preto grande."""
    pagina = np.full((1120, 800, 3), 245, dtype=np.uint8)
    for indice, linha in enumerate(LINHAS_TEXTO):
        cv2.putText(
            pagina,
            linha,
            (60, 180 + indice * 140),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.8,
            (20, 20, 20),
            5,
            cv2.LINE_AA,
        )
    return pagina


def _foto_documento() -> np.ndarray:
    """Projeta a página plana em ângulo sobre uma mesa escura, como numa foto de celular."""
    pagina = _pagina_plana()
    altura, largura = pagina.shape[:2]
    origem = np.array(
        [[0, 0], [largura - 1, 0], [largura - 1, altura - 1], [0, altura - 1]], dtype=np.float32
    )
    matriz = cv2.getPerspectiveTransform(origem, CANTOS_FOLHA)
    fundo = np.full((ALTURA_FOTO, LARGURA_FOTO, 3), 55, dtype=np.uint8)
    return cv2.warpPerspective(
        pagina,
        matriz,
        (LARGURA_FOTO, ALTURA_FOTO),
        dst=fundo,
        borderMode=cv2.BORDER_TRANSPARENT,
    )


@pytest.fixture
def pagina_plana() -> np.ndarray:
    return _pagina_plana()


@pytest.fixture
def foto_documento() -> np.ndarray:
    return _foto_documento()


@pytest.fixture
def foto_documento_jpeg(foto_documento: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", foto_documento)[1].tobytes()


@pytest.fixture
def pagina_plana_png(pagina_plana: np.ndarray) -> bytes:
    return cv2.imencode(".png", pagina_plana)[1].tobytes()
