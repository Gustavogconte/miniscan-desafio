"""Compara as leituras de cada conjunto com o gabarito e grava as tabelas de resultado.

Para cada conjunto em <saída>/leituras/, e cada variante lida (paddle, paddle+aplanar,
indra-original, indra+aplanar+dicionario...), calcula o erro por caractere na ordem do
texto, as palavras acentuadas certas (e as que saíram só com outro acento ou sem acento), as
palavras certas e o tempo médio por página. Nas páginas com tabela, conta também as células
lidas e, na leitura do indra-original (o único que monta a tabela em HTML), as células na
linha e na coluna certas.

O gabarito de cada página é o .txt com o mesmo nome, na pasta das imagens geradas
(<saída>/conjuntos/<conjunto>/) ou em avaliacao/gabaritos/<conjunto>/. Num conjunto sem
gabarito (as fotos pessoais), a referência é a leitura do PP-OCRv5 sem ajustes (paddle):
quantas das palavras acentuadas que ele leu, e que existem na lista de palavras, a variante
também leu, e quantas a variante leu com acento onde ele leu sem. Desses conjuntos só saem
números agregados.

Uso (na pasta backend): uv run python ../avaliacao/avaliar.py [--saida PASTA] [conjunto ...]
"""

import argparse
import gzip
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (  # noqa: E402
    AVALIACAO,
    BACKEND,
    PALAVRA,
    SAIDA_PADRAO,
    erros_de_caractere,
    gravar_texto,
    ler_texto,
    normalizar,
    palavras_acentuadas,
    palavras_certas,
    sem_acentos,
    tem_acento,
    texto_corrido,
)

ORDEM = [
    "paddle", "paddle+dicionario", "paddle+aplanar", "paddle+aplanar+dicionario",
    "indra-original", "indra", "indra+dicionario", "indra+aplanar", "indra+aplanar+dicionario",
]  # fmt: skip
NOMES = {
    "paddle": "PP-OCRv5 (caminho de antes)",
    "paddle+dicionario": "PP-OCRv5 + dicionário",
    "paddle+aplanar": "PP-OCRv5 + aplanar",
    "paddle+aplanar+dicionario": "PP-OCRv5 + aplanar + dicionário",
    "indra-original": "Indra como vem",
    "indra": "Indra (configuração da API)",
    "indra+dicionario": "Indra + dicionário",
    "indra+aplanar": "Indra + aplanar",
    "indra+aplanar+dicionario": "Indra + aplanar + dicionário (produto)",
}


def lista_de_palavras() -> set[str]:
    bruto = gzip.decompress((BACKEND / "app" / "dados" / "palavras_ptbr.txt.gz").read_bytes())
    return {p.lower() for p in bruto.decode("utf-8").splitlines()}


def gabarito(conjunto: str, pagina: str, saida: Path) -> Path | None:
    for pasta in (saida / "conjuntos" / conjunto, AVALIACAO / "gabaritos" / conjunto):
        if (pasta / f"{pagina}.txt").is_file():
            return pasta / f"{pagina}.txt"
    return None


def tabela_do_markdown(markdown: str) -> list[list[str]]:
    trecho = re.search(r"<table>.*?</table>", markdown or "", re.S)
    if not trecho:
        return []
    linhas = []
    for tr in re.findall(r"<tr>(.*?)</tr>", trecho.group(0), re.S):
        celulas = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        linhas.append([normalizar(html.unescape(re.sub(r"<[^>]+>", " ", c))) for c in celulas])
    return linhas


def medir_com_gabarito(conjunto: str, leituras: dict, saida: Path) -> dict:
    erros = letras = acentuadas = certas = outro = palavras = palavras_ok = 0
    celulas = celulas_lidas = celulas_no_lugar = 0
    tempos = []
    for pagina, leitura in leituras.items():
        caminho = gabarito(conjunto, pagina, saida)
        if caminho is None:
            continue
        verdade = ler_texto(caminho)
        e, n = erros_de_caractere(verdade, leitura["texto"])
        erros, letras = erros + e, letras + n
        a, c, o = palavras_acentuadas(verdade, leitura["texto"])
        acentuadas, certas, outro = acentuadas + a, certas + c, outro + o
        p, ok = palavras_certas(verdade, leitura["texto"])
        palavras, palavras_ok = palavras + p, palavras_ok + ok
        tempos.append(leitura["s"])
        celulas_json = caminho.with_suffix(".json")
        if celulas_json.is_file():
            verdadeiras = json.loads(ler_texto(celulas_json))
            corrido = texto_corrido(leitura["texto"])
            lista = [normalizar(c) for linha in verdadeiras for c in linha if c]
            celulas += len(lista)
            celulas_lidas += sum(1 for c in lista if c in corrido)
            montada = tabela_do_markdown(leitura.get("markdown") or "")
            celulas_no_lugar += sum(
                1
                for i, linha in enumerate(verdadeiras)
                for j, c in enumerate(linha)
                if c and i < len(montada) and j < len(montada[i]) and montada[i][j] == normalizar(c)
            )
    if not tempos:
        return {}
    resultado = {
        "paginas": len(tempos),
        "cer": erros / letras,
        "acentuadas": acentuadas,
        "acentuadas_certas": certas,
        "acentuadas_outro_acento": outro,
        "palavras": palavras,
        "palavras_certas": palavras_ok,
        "s_por_pagina": sum(tempos) / len(tempos),
    }
    if celulas:
        resultado.update(
            celulas=celulas, celulas_lidas=celulas_lidas, celulas_no_lugar=celulas_no_lugar
        )
    return resultado


def medir_contra_referencia(leituras: dict, referencia: dict, validas: set[str]) -> dict:
    total = no_dicionario = iguais = da_referencia = a_mais = 0
    tempos = []
    for pagina, leitura in leituras.items():
        lidas = [p.lower() for p in PALAVRA.findall(texto_corrido(leitura["texto"])) if len(p) >= 3]
        total += len(lidas)
        no_dicionario += sum(1 for p in lidas if p in validas)
        ref = [
            p.lower()
            for p in PALAVRA.findall(texto_corrido(referencia[pagina]["texto"]))
            if len(p) >= 3
        ]
        acentuadas_ref = [p for p in ref if p in validas and tem_acento(p)]
        saco = Counter(lidas)
        for p in acentuadas_ref:
            if saco[p] > 0:
                saco[p] -= 1
                iguais += 1
        da_referencia += len(acentuadas_ref)
        saco_ref = Counter(ref)
        for p in lidas:
            if not tem_acento(p):
                continue
            if saco_ref[p] > 0:
                saco_ref[p] -= 1
            elif saco_ref[sem_acentos(p)] > 0:
                saco_ref[sem_acentos(p)] -= 1
                a_mais += 1
        tempos.append(leitura["s"])
    return {
        "paginas": len(tempos),
        "no_dicionario": no_dicionario / max(1, total),
        "acentuadas_da_referencia": da_referencia,
        "acentuadas_iguais": iguais,
        "acento_a_mais": a_mais,
        "s_por_pagina": sum(tempos) / len(tempos),
    }


def tabela_markdown(conjunto: str, medidas: dict[str, dict]) -> str:
    variantes = [v for v in ORDEM if v in medidas] + sorted(set(medidas) - set(ORDEM))
    primeira = medidas[variantes[0]]
    if "cer" in primeira:
        cabecalho = (
            "| Variante | Erro por caractere | Acentuadas certas (outro acento) "
            "| Palavras certas | Tempo por página |"
        )
        if "celulas" in primeira:
            cabecalho += " Células lidas | Células no lugar |"
        linhas = [cabecalho, "|" + "---|" * (cabecalho.count("|") - 1)]
        for v in variantes:
            m = medidas[v]
            certas, acentuadas = m["acentuadas_certas"], m["acentuadas"]
            palavras = m["palavras_certas"] / max(1, m["palavras"])
            linha = (
                f"| {NOMES.get(v, v)} | {m['cer']:.2%} | {certas}/{acentuadas} = "
                f"{certas / max(1, acentuadas):.1%} ({m['acentuadas_outro_acento']}) | "
                f"{palavras:.1%} | {m['s_por_pagina']:.2f} s |"
            )
            if "celulas" in m:
                no_lugar = (
                    f"{m['celulas_no_lugar']}/{m['celulas']}"
                    if v == "indra-original"
                    else "não monta"
                )
                linha += f" {m['celulas_lidas']}/{m['celulas']} | {no_lugar} |"
            linhas.append(linha)
    else:
        linhas = [
            "| Variante | Palavras na lista | Acentuadas iguais às do PP-OCRv5 | Acento a mais "
            "| Tempo por página |",
            "|---|---|---|---|---|",
        ]
        for v in variantes:
            m = medidas[v]
            iguais = f"{m['acentuadas_iguais']}/{m['acentuadas_da_referencia']}"
            linhas.append(
                f"| {NOMES.get(v, v)} | {m['no_dicionario']:.1%} | {iguais} | "
                f"{m['acento_a_mais']} | {m['s_por_pagina']:.2f} s |"
            )
    return f"### {conjunto} ({primeira['paginas']} páginas)\n\n" + "\n".join(linhas) + "\n"


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    argumentos.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    argumentos.add_argument("conjuntos", nargs="*")
    args = argumentos.parse_args()
    pasta = args.saida / "leituras"
    conjuntos = args.conjuntos or sorted(p.name for p in pasta.iterdir() if p.is_dir())
    validas = lista_de_palavras()
    resumo, texto = {}, []
    for conjunto in conjuntos:
        leituras = {
            a.stem: json.loads(ler_texto(a)) for a in sorted((pasta / conjunto).glob("*.json"))
        }
        com_gabarito = any(gabarito(conjunto, p, args.saida) for p in next(iter(leituras.values())))
        if com_gabarito:
            medidas = {
                v: m
                for v, l_ in leituras.items()
                if (m := medir_com_gabarito(conjunto, l_, args.saida))
            }
        elif "paddle" in leituras:
            medidas = {
                v: medir_contra_referencia(l_, leituras["paddle"], validas)
                for v, l_ in leituras.items()
            }
        else:
            continue
        resumo[conjunto] = medidas
        texto.append(tabela_markdown(conjunto, medidas))
        # Um arquivo por conjunto: as leituras das fotos pessoais ficam fora do repositório,
        # mas a tabela agregada delas entra aqui.
        resultados = AVALIACAO / "resultados"
        gravar_texto(
            resultados / f"{conjunto}.json", json.dumps(medidas, ensure_ascii=False, indent=1)
        )
        gravar_texto(resultados / f"{conjunto}.md", texto[-1])
    print("\n".join(texto))


if __name__ == "__main__":
    main()
