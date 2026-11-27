"""Os dois motores de leitura: configuração, alfabeto do português e saída comum."""

import numpy as np
import pytest

from app.config import Configuracoes
from app.motores_ocr import SessaoComAlfabeto, classe_permitida, criar_motor


def test_motor_padrao_e_o_indra(monkeypatch):
    monkeypatch.delenv("MINISCAN_MOTOR_OCR", raising=False)
    assert Configuracoes().motor_ocr == "indra"
    monkeypatch.setenv("MINISCAN_MOTOR_OCR", " Paddle ")
    assert Configuracoes().motor_ocr == "paddle"


def test_motor_desconhecido_e_recusado():
    with pytest.raises(ValueError, match="desconhecido"):
        criar_motor("tesseract", threads=1)


@pytest.mark.parametrize("simbolo", ["a", "Z", "7", "ç", "Ã", "ü", " ", "º", "§", "–", "€"])
def test_alfabeto_aceita_o_portugues(simbolo):
    assert classe_permitida(simbolo)


@pytest.mark.parametrize("simbolo", ["ò", "è", "ñ", "ß", "ж", "α", "\\frac"])
def test_alfabeto_recusa_letras_de_outras_linguas_e_comandos(simbolo):
    assert not classe_permitida(simbolo)


class SessaoFalsa:
    """Uma leitura de 3 passos em que a melhor classe do passo 1 é proibida."""

    def __init__(self):
        logits = np.full((1, 3, 4), -5.0, np.float32)
        logits[0, 0, 1] = 3.0  # passo 0: classe 1
        logits[0, 1, 3] = 4.0  # passo 1: classe 3 (proibida), seguida da 2
        logits[0, 1, 2] = 2.0
        logits[0, 2, 0] = 3.0  # passo 2: o branco do CTC
        self.logits = logits

    def run(self, nomes, entrada, opcoes=None):
        saidas = {
            "ids": self.logits.argmax(-1).astype(np.int64),
            "lengths": np.array([3]),
            "logits": self.logits.copy(),
        }
        return [saidas[nome] for nome in nomes]

    def get_outputs(self):
        return ["ids", "lengths", "logits"]


def test_sessao_com_alfabeto_troca_a_classe_proibida_pela_melhor_permitida():
    permitidas = np.array([True, True, True, False])  # branco, a, b e uma proibida
    sessao = SessaoComAlfabeto(SessaoFalsa(), permitidas)
    ids, _, logits = sessao.run(["ids", "lengths", "logits"], {})
    assert ids.tolist() == [[1, 2, 0]]
    assert logits[0, 1, 3] < -1e3
    assert sessao.get_outputs() == ["ids", "lengths", "logits"]  # o resto passa direto
