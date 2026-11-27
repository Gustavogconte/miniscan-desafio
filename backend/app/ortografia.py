"""Correção cautelosa de acentos, depois da leitura do texto.

O leitor de linhas às vezes perde o acento ("municipio"), troca por outro ("referéncia",
"dispôe") ou põe um onde não há ("Ativídades"). A correção só mexe em palavra que não
existe, e só nos acentos:

1. Palavra de uma letra, ou que existe (está na lista de palavras ou aparece pelo menos 3
   vezes no corpus), fica como está. Por isso "esta" e "está" nunca se trocam: isso pede o
   contexto da frase.
2. Palavra toda em maiúsculas e sem acento fica como está, porque nome em RG e CNH e campo
   de formulário costumam vir assim. Sem esta regra, nas 14 fotos reais da avaliação a
   correção punha uns 45 acentos onde o documento não tinha.
3. Se uma forma da palavra com outros acentos existe, a palavra vira essa forma; havendo
   mais de uma, vence a que mantém mais letras iguais à lida e, depois, a mais frequente.
4. As maiúsculas e minúsculas da palavra lida ficam.

Limite conhecido: palavra impressa com acento fora do padrão vira a forma da lista
("Itaipú" vira "Itaipu"). Medido (docs/avaliacao-ocr.md): no conjunto difícil, as palavras
acentuadas certas do Indra vão de 96,1% para 97,8%, e as do PP-OCRv5 de 95,5% para 97,7%.

A lista de palavras é a do IME-USP, preparada a partir do Dicionário br.ispell de Ricardo
Ueda Karpischek (CC BY 4.0); as frequências vêm de artigos destacados da Wikipédia em
português (CC BY-SA 4.0). Ver app/dados/LEIA-ME.md e scripts/gerar_dados_ortografia.py.
"""

import gzip
import re
import threading
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DADOS = Path(__file__).resolve().parent / "dados"
# Uma palavra fora da lista que aparece pelo menos isto no corpus também existe (a lista não
# tem "itens" nem "item", por exemplo).
USOS_MINIMOS_NO_CORPUS = 3
PALAVRA = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿĀ-ɏ]+")


def sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def tem_acento(palavra: str) -> bool:
    return palavra != sem_acentos(palavra)


@dataclass(frozen=True)
class Vocabulario:
    validas: frozenset[str]  # em minúsculas
    # Forma sem acento -> formas válidas com acento (só as que têm algum acento).
    acentuadas: dict[str, tuple[str, ...]]
    frequencia: dict[str, int]


def _linhas_do_gzip(nome: str) -> list[str]:
    return gzip.decompress((DADOS / nome).read_bytes()).decode("utf-8").splitlines()


_trava = threading.Lock()
_vocabulario: Vocabulario | None = None


def vocabulario() -> Vocabulario:
    """Carregado uma vez por processo (cerca de 1 s e 40 MB)."""
    global _vocabulario
    if _vocabulario is None:
        with _trava:
            if _vocabulario is None:
                frequencia = {}
                for linha in _linhas_do_gzip("frequencias_wikipedia.txt.gz"):
                    palavra, _, contagem = linha.partition("\t")
                    frequencia[palavra] = int(contagem)
                validas = {p.lower() for p in _linhas_do_gzip("palavras_ptbr.txt.gz")}
                validas |= {p for p, n in frequencia.items() if n >= USOS_MINIMOS_NO_CORPUS}
                acentuadas: dict[str, list[str]] = {}
                for palavra in validas:
                    if tem_acento(palavra):
                        acentuadas.setdefault(sem_acentos(palavra), []).append(palavra)
                _vocabulario = Vocabulario(
                    validas=frozenset(validas),
                    acentuadas={b: tuple(sorted(p)) for b, p in acentuadas.items()},
                    frequencia=frequencia,
                )
    return _vocabulario


def _letras_iguais(a: str, b: str) -> int:
    return sum(1 for x, y in zip(a, b, strict=False) if x == y)


@lru_cache(maxsize=65536)
def corrigir_palavra(palavra: str) -> str:
    minuscula = palavra.lower()
    vocab = vocabulario()
    if len(palavra) < 2 or minuscula in vocab.validas:
        return palavra
    if palavra.isupper() and not tem_acento(palavra):
        return palavra
    base = sem_acentos(minuscula)
    candidatas = list(vocab.acentuadas.get(base, ()))
    if base in vocab.validas:
        candidatas.append(base)  # o acento lido estava sobrando ("Ativídades")
    if not candidatas:
        return palavra
    melhor = max(
        candidatas,
        key=lambda c: (_letras_iguais(c, minuscula), vocab.frequencia.get(c, 0), c),
    )
    if palavra.isupper():
        return melhor.upper()
    if palavra[0].isupper():
        return melhor[0].upper() + melhor[1:]
    return melhor


def corrigir_acentos(texto: str) -> str:
    """O texto com os acentos corrigidos palavra por palavra (o resto fica igual)."""
    return PALAVRA.sub(lambda m: corrigir_palavra(m.group(0)), unicodedata.normalize("NFC", texto))
