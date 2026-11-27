"""Correção cautelosa de acentos depois da leitura do texto."""

import pytest

from app.ortografia import corrigir_acentos, corrigir_palavra


@pytest.mark.parametrize(
    ("lida", "corrigida"),
    [
        ("municipio", "município"),  # acento que sumiu
        ("referéncia", "referência"),  # outro acento do português
        ("dispôe", "dispõe"),
        ("eletrònica", "eletrônica"),  # acento que não existe em português
        ("Ativídades", "Atividades"),  # acento que sobrou
        ("PREVIDÈNCIA", "PREVIDÊNCIA"),  # em maiúsculas, o acento errado é trocado
        ("Municipio", "Município"),  # a maiúscula inicial fica
    ],
)
def test_corrige_palavra_que_nao_existe(lida, corrigida):
    assert corrigir_palavra(lida) == corrigida


@pytest.mark.parametrize(
    "palavra",
    [
        "esta",  # existe: "esta" e "está" pedem o contexto da frase
        "está",
        "e",
        "é",
        "itens",  # fora da lista, mas comum no corpus
        "JOAO",  # nome em maiúsculas sem acento, como em RG e CNH
        "MUNICIPIO",
        "MUNICÍPIO",
        "Xyzwq",  # sem forma acentuada que exista
    ],
)
def test_nao_mexe_no_que_existe_nem_em_maiusculas_sem_acento(palavra):
    assert corrigir_palavra(palavra) == palavra


def test_corrige_so_as_palavras_e_mantem_o_resto_do_texto():
    lida = "O municipio, nº 12 (R$ 1.236,90) dispôe:\nreferéncia 3-A; esta pronta."
    assert corrigir_acentos(lida) == (
        "O município, nº 12 (R$ 1.236,90) dispõe:\nreferência 3-A; esta pronta."
    )


def test_texto_vazio():
    assert corrigir_acentos("") == ""
