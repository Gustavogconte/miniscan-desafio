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

As medidas saem por tipo de deformação, para todas as fotos e separadas pelas fotos em que a
detecção de cantos achou a folha ou não: sem ela, a página lida é a moldura padrão da foto,
que no app a pessoa ajusta à mão antes da leitura.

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


def medir_foto(leitura: dict, referencia: str, campo: str) -> tuple[int, int, int, int, float]:
    """(erros, letras, palavras, recuperadas, segundos) da leitura de uma foto."""
    erros, letras = erros_de_caractere(referencia, leitura[campo])
    palavras, recuperadas = palavras_recuperadas(referencia, leitura[campo])
    return erros, letras, palavras, recuperadas, leitura["s_retificar"] + leitura[f"s_{campo}"]


def somar(medidas: list[tuple[int, int, int, int, float]]) -> dict:
    colunas = zip(*medidas, strict=True)
    erros, letras, palavras, recuperadas, segundos = (sum(coluna) for coluna in colunas)
    return {
        "fotos": len(medidas),
        "cer": erros / max(1, letras),
        "palavras_recuperadas": recuperadas / max(1, palavras),
        "falhas": sum(1 for _, _, p, r, _ in medidas if p > 0 and r < 0.1 * p),
        "s_por_foto": segundos / max(1, len(medidas)),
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
    grupos = {tipo: [c for c in comuns if c.startswith(tipo + "/")] for tipo in TIPOS}
    grupos["todos"] = comuns
    # A detecção de cantos é a mesma para os dois motores (a mesma foto, o mesmo detector).
    achada = {c for c in comuns if all(d[c]["cantos_por"] == "True" for d in leituras.values())}
    grupos["folha achada"] = [c for c in comuns if c in achada]
    grupos["folha não achada"] = [c for c in comuns if c not in achada]
    resumo, linhas = {}, []
    cabecalho = (
        "| Motor | Página | Referência | Tipo | Fotos | Erro por caractere | Palavras recuperadas "
        "| Falhas | Tempo por foto |"
    )
    linhas += [cabecalho, "|---|---|---|---|---|---|---|---|---|"]
    for motor, dados in leituras.items():
        for referencia, refs in leituras.items():
            for campo, rotulo in (("foto", "retificada"), ("foto_aplanada", "aplanada")):
                # Cada foto é medida uma vez e entra nos grupos dela.
                por_foto = {c: medir_foto(dados[c], refs[c]["digital"], campo) for c in comuns}
                for tipo, chaves in grupos.items():
                    if not chaves:
                        continue
                    m = somar([por_foto[c] for c in chaves])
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
