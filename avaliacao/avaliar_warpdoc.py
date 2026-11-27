"""Compara as leituras do WarpDoc com as da versão digital plana, por tipo de deformação.

Para cada motor e cada foto, a leitura da foto (sem e com aplanar) é comparada com duas
referências: a leitura da versão digital pelo mesmo motor e pela leitura do outro motor, para
que nenhum motor ganhe só por concordar consigo mesmo. As medidas:

- erro por caractere (CER), com o texto na ordem em que sai;
- palavras recuperadas: das palavras da referência, quantas aparecem na leitura da foto
  (saco de palavras, sem olhar a ordem): em páginas de duas colunas deformadas, a ordem das
  linhas muda mesmo com as letras certas;
- fotos em que a leitura saiu vazia ou com menos de 10% das palavras da referência;
- tempo médio da leitura de uma foto (retificar, aplanar e ler).

Uso (na pasta backend): uv run python ../avaliacao/avaliar_warpdoc.py [--saida PASTA]
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import AVALIACAO, PALAVRA, erros_de_caractere, gravar_texto, texto_corrido  # noqa: E402
from warpdoc import TIPOS  # noqa: E402

NOMES = {"paddle": "PP-OCRv5", "indra": "Indra"}


def palavras_recuperadas(referencia: str, lido: str) -> tuple[int, int]:
    ref = Counter(p.lower() for p in PALAVRA.findall(texto_corrido(referencia)))
    lidas = Counter(p.lower() for p in PALAVRA.findall(texto_corrido(lido)))
    return sum(ref.values()), sum(min(n, lidas[p]) for p, n in ref.items())


def medir(leituras: dict, referencias: dict, campo: str, chaves: list[str]) -> dict:
    erros = letras = palavras = recuperadas = falhas = 0
    tempos = []
    for chave in chaves:
        ref = referencias[chave]["digital"]
        lido = leituras[chave][campo]
        e, n = erros_de_caractere(ref, lido)
        erros, letras = erros + e, letras + n
        p, r = palavras_recuperadas(ref, lido)
        palavras, recuperadas = palavras + p, recuperadas + r
        falhas += p > 0 and r < 0.1 * p
        tempos.append(leituras[chave]["s_retificar"] + leituras[chave][f"s_{campo}"])
    return {
        "fotos": len(chaves),
        "cer": erros / max(1, letras),
        "palavras_recuperadas": recuperadas / max(1, palavras),
        "falhas": falhas,
        "s_por_foto": sum(tempos) / max(1, len(tempos)),
    }


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    argumentos.add_argument("--saida", type=Path, default=AVALIACAO / "saida")
    args = argumentos.parse_args()
    leituras = {
        motor: json.loads((args.saida / "warpdoc" / f"{motor}.json").read_bytes().decode("utf-8"))
        for motor in NOMES
        if (args.saida / "warpdoc" / f"{motor}.json").is_file()
    }
    # Só as fotos lidas pelos dois motores entram na comparação.
    comuns = sorted(set.intersection(*(set(l_) for l_ in leituras.values())))
    resumo, linhas = {}, []
    cabecalho = (
        "| Motor | Página | Referência | Tipo | Fotos | Erro por caractere | Palavras recuperadas "
        "| Falhas | Tempo por foto |"
    )
    linhas += [cabecalho, "|---|---|---|---|---|---|---|---|---|"]
    for motor, dados in leituras.items():
        for referencia, refs in leituras.items():
            for campo, rotulo in (("foto", "retificada"), ("foto_aplanada", "aplanada")):
                for tipo in (*TIPOS, "todos"):
                    chaves = [c for c in comuns if tipo == "todos" or c.startswith(tipo + "/")]
                    if not chaves:
                        continue
                    m = medir(dados, refs, campo, chaves)
                    resumo[f"{motor}|{campo}|{referencia}|{tipo}"] = m
                    linhas.append(
                        f"| {NOMES[motor]} | {rotulo} | {NOMES[referencia]} | {tipo} | "
                        f"{m['fotos']} | {m['cer']:.1%} | {m['palavras_recuperadas']:.1%} | "
                        f"{m['falhas']} | {m['s_por_foto']:.2f} s |"
                    )
    texto = "### WarpDoc\n\n" + "\n".join(linhas) + "\n"
    gravar_texto(
        AVALIACAO / "resultados" / "warpdoc.json", json.dumps(resumo, ensure_ascii=False, indent=1)
    )
    gravar_texto(AVALIACAO / "resultados" / "warpdoc.md", texto)
    print(texto)


if __name__ == "__main__":
    main()
