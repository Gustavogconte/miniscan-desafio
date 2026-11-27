"""Gera os dados da correção de acentos (app/ortografia.py) em app/dados/.

- palavras_ptbr.txt.gz: a lista de palavras do português brasileiro do IME-USP
  (https://www.ime.usp.br/~pf/dicios/br-utf8.txt), preparada a partir do Dicionário
  br.ispell de Ricardo Ueda Karpischek, sob licença CC BY 4.0.
- frequencias_wikipedia.txt.gz: quantas vezes cada palavra aparece (as que aparecem pelo
  menos 2 vezes) no texto de artigos destacados da Wikipédia em português (CC BY-SA 4.0).
  A lista de artigos vai junto, em artigos_wikipedia.txt.

Com --corpus, usa uma pasta de artigos já baixados (um .txt por artigo, o nome é o título);
sem ela, baixa os artigos pela API da Wikipédia, com pausa entre os pedidos (a API limita).
Os artigos usados nas páginas de teste da avaliação (avaliacao/) nunca entram.

Uso (na pasta backend): uv run python scripts/gerar_dados_ortografia.py [--corpus PASTA]
"""

import argparse
import gzip
import hashlib
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

DADOS = Path(__file__).resolve().parents[1] / "app" / "dados"
URL_PALAVRAS = "https://www.ime.usp.br/~pf/dicios/br-utf8.txt"
API_WIKIPEDIA = "https://pt.wikipedia.org/w/api.php"
CABECALHO = {"User-Agent": "miniscan-dados-ortografia/1.0 (avaliacao academica)"}
PALAVRA = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿĀ-ɏ]+")
# Os artigos de onde saem as páginas de teste da avaliação (avaliacao/dados/wikipedia/).
ARTIGOS_DE_TESTE = {
    "Sistema Único de Saúde", "Imposto de renda no Brasil", "Carteira Nacional de Habilitação",
    "Consolidação das Leis do Trabalho", "Código de Defesa do Consumidor",
    "Lei Geral de Proteção de Dados Pessoais", "Previdência social no Brasil",
    "Nota fiscal eletrônica", "Condomínio", "Cadastro de Pessoas Físicas",
    "Fundo de Garantia do Tempo de Serviço", "Exame Nacional do Ensino Médio",
}  # fmt: skip
QUANTOS_ARTIGOS = 300


def _baixar(url: str) -> bytes:
    for tentativa in range(6):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=CABECALHO), timeout=60
            ) as r:
                return r.read()
        except Exception:  # noqa: BLE001 (a API devolve 429 quando limita)
            time.sleep(30 * (tentativa + 1))
    raise RuntimeError(f"não consegui baixar {url}")


def _api(**parametros) -> dict:
    url = API_WIKIPEDIA + "?" + urllib.parse.urlencode({"format": "json", **parametros})
    return json.loads(_baixar(url).decode("utf-8"))


def _texto_do_artigo(titulo: str) -> str:
    resposta = _api(action="query", prop="extracts", explaintext=1, redirects=1, titles=titulo)
    texto = next(iter(resposta["query"]["pages"].values())).get("extract", "")
    secoes_finais = r"\n==\s*(Referências|Ver também|Ligações externas|Bibliografia|Notas)\s*=="
    texto = re.split(secoes_finais, texto)[0]
    return re.sub(r"^=+.*=+\s*$", "", texto, flags=re.M)


def _artigos_destacados() -> list[str]:
    titulos, continuar = [], {}
    while True:
        resposta = _api(
            action="query", list="categorymembers", cmtitle="Categoria:!Artigos destacados",
            cmlimit=500, **continuar,
        )  # fmt: skip
        for membro in resposta["query"]["categorymembers"]:
            if membro["ns"] in (0, 1):
                titulos.append(
                    membro["title"].split(":", 1)[1] if membro["ns"] == 1 else membro["title"]
                )
        if "continue" not in resposta:
            return titulos
        continuar = {"cmcontinue": resposta["continue"]["cmcontinue"]}
        time.sleep(1.5)


def _corpus(pasta: Path | None) -> dict[str, str]:
    if pasta is not None:
        return {a.stem: a.read_text(encoding="utf-8") for a in sorted(pasta.glob("*.txt"))}
    textos = {}
    for titulo in _artigos_destacados():
        if titulo in ARTIGOS_DE_TESTE or len(textos) >= QUANTOS_ARTIGOS:
            continue
        textos[titulo] = _texto_do_artigo(titulo)
        time.sleep(1.5)
    return textos


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    argumentos.add_argument("--corpus", type=Path, help="pasta com os artigos já baixados")
    pasta = argumentos.parse_args().corpus
    DADOS.mkdir(parents=True, exist_ok=True)

    bruto = _baixar(URL_PALAVRAS)
    palavras = sorted(
        {
            unicodedata.normalize("NFC", p.strip())
            for p in bruto.decode("utf-8").splitlines()
            if p.strip()
        }
    )
    (DADOS / "palavras_ptbr.txt.gz").write_bytes(
        gzip.compress("\n".join(palavras).encode("utf-8"), mtime=0)
    )

    textos = _corpus(pasta)
    proibidos = {re.sub(r"[^\w]+", "_", t) for t in ARTIGOS_DE_TESTE}
    textos = {t: x for t, x in textos.items() if t not in ARTIGOS_DE_TESTE and t not in proibidos}
    contagem = Counter()
    for texto in textos.values():
        contagem.update(p.lower() for p in PALAVRA.findall(unicodedata.normalize("NFC", texto)))
    linhas = [
        f"{p}\t{n}"
        for p, n in sorted(contagem.items(), key=lambda par: (-par[1], par[0]))
        if n >= 2
    ]
    (DADOS / "frequencias_wikipedia.txt.gz").write_bytes(
        gzip.compress("\n".join(linhas).encode("utf-8"), mtime=0)
    )
    titulos = sorted(" ".join(t.replace("_", " ").split()) for t in textos)
    (DADOS / "artigos_wikipedia.txt").write_bytes(("\n".join(titulos) + "\n").encode("utf-8"))
    letras = sum(len(x) for x in textos.values())
    print(
        f"palavras: {len(palavras)} (SHA-256 da lista baixada {hashlib.sha256(bruto).hexdigest()})"
    )
    print(f"frequências: {len(linhas)} palavras, de {len(textos)} artigos e {letras} letras")


if __name__ == "__main__":
    main()
