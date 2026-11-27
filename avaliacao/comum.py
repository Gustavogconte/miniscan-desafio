"""Funções comuns da avaliação do OCR: caminhos, normalização do texto e medidas.

As medidas usadas no artigo:

- erro por caractere (CER): distância de edição (Levenshtein) entre o texto lido e o
  gabarito, dividida pelo tamanho do gabarito, com o texto na ordem em que sai (uma linha
  fora do lugar conta como erro);
- palavras acentuadas certas: das palavras do gabarito com acento e pelo menos 3 letras,
  quantas aparecem iguais no texto lido (contagem por saco de palavras, sem olhar a ordem),
  e quantas aparecem só com outro acento ou sem acento;
- palavras certas: o mesmo, para todas as palavras do gabarito.

Antes de comparar, os dois textos passam pela mesma normalização: NFC, travessão e meia-risca
viram hífen, as aspas curvas viram retas, o sinal de grau vira o ordinal (º) e os espaços se
juntam num só. São trocas que a imagem não distingue.
"""

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np

AVALIACAO = Path(__file__).resolve().parent
REPOSITORIO = AVALIACAO.parent
BACKEND = REPOSITORIO / "backend"
SAIDA_PADRAO = AVALIACAO / "saida"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

TROCAS = str.maketrans({"–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "°": "º"})
PALAVRA = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿĀ-ɏ]+")


def normalizar(texto: str) -> str:
    return " ".join(unicodedata.normalize("NFC", texto).translate(TROCAS).split())


def texto_corrido(texto: str) -> str:
    """O texto todo numa linha só, normalizado (as quebras de linha viram espaço)."""
    return normalizar(" ".join(texto.splitlines()))


def sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def tem_acento(palavra: str) -> bool:
    return palavra != sem_acentos(palavra)


def levenshtein(a: str, b: str) -> int:
    """Distância de edição, uma linha da tabela por vez (numpy)."""
    if not a:
        return len(b)
    if not b:
        return len(a)
    bv = np.frombuffer(b.encode("utf-32-le"), dtype=np.uint32)
    indices = np.arange(len(b) + 1, dtype=np.int64)
    anterior = indices.copy()
    for i, letra in enumerate(a, 1):
        custo = (bv != ord(letra)).astype(np.int64)
        atual = np.empty(len(b) + 1, dtype=np.int64)
        atual[0] = i
        atual[1:] = np.minimum(anterior[1:] + 1, anterior[:-1] + custo)
        anterior = np.minimum.accumulate(atual - indices) + indices
    return int(anterior[-1])


def erros_de_caractere(verdade: str, lido: str) -> tuple[int, int]:
    """(distância de edição, tamanho do gabarito), com os textos corridos."""
    v, l_ = texto_corrido(verdade), texto_corrido(lido)
    return levenshtein(v, l_), len(v)


def palavras_acentuadas(verdade: str, lido: str) -> tuple[int, int, int]:
    """(acentuadas no gabarito, lidas iguais, lidas só com outro acento ou sem acento)."""
    gabarito = [p for p in PALAVRA.findall(texto_corrido(verdade)) if len(p) >= 3 and tem_acento(p)]
    lidas = Counter(PALAVRA.findall(texto_corrido(lido)))
    por_base = Counter()
    for palavra, n in lidas.items():
        por_base[sem_acentos(palavra)] += n
    certas = outro_acento = 0
    for palavra in gabarito:
        if lidas[palavra] > 0:
            lidas[palavra] -= 1
            por_base[sem_acentos(palavra)] -= 1
            certas += 1
        elif por_base[sem_acentos(palavra)] > 0:
            por_base[sem_acentos(palavra)] -= 1
            outro_acento += 1
    return len(gabarito), certas, outro_acento


def palavras_certas(verdade: str, lido: str) -> tuple[int, int]:
    """(palavras no gabarito, quantas aparecem iguais no texto lido)."""
    gabarito = Counter(PALAVRA.findall(texto_corrido(verdade)))
    lidas = Counter(PALAVRA.findall(texto_corrido(lido)))
    return sum(gabarito.values()), sum(min(n, lidas[p]) for p, n in gabarito.items())


def ler_texto(caminho: Path) -> str:
    return caminho.read_bytes().decode("utf-8")


def gravar_texto(caminho: Path, texto: str) -> None:
    """Grava em UTF-8 com quebras de linha LF (o Python no Windows gravaria CRLF)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(texto.encode("utf-8"))
