"""Lê as páginas de um conjunto com um motor e grava as leituras em JSON.

Motores:
- paddle: o PP-OCRv5 latino pelo caminho da API (o motor anterior, hoje de reserva);
- indra: o Indra pelo caminho da API (detector, leitor latino com o alfabeto do português
  e orientação; ordem de linhas da API);
- indra-original: o Indra 1.2.0 como vem no pacote, com todos os modelos (escrita, letra de
  mão, modelo de linguagem, ordem de leitura e tabelas) e a ordem de leitura dele, sem o
  leitor de fórmulas. Baixa os modelos do Hugging Face na primeira vez (~87 MB).

Para paddle e indra, cada página é lida com e sem o aplanamento, e cada leitura é gravada sem
e com a correção de acentos: as quatro variantes saem de duas leituras. O tempo é o da leitura
inteira (aplanar, motor e ordem de linhas); o da correção de acentos vai separado.

Com --retificar, a entrada é a foto original (como a do app): os cantos saem do detector da
API (DocAligner e OpenCV, na cópia de 1280 px) e a página é endireitada com a homografia da API.

Uso (na pasta backend):
  uv run python ../avaliacao/ler.py --motor indra --conjunto PASTA [--retificar] [--saida PASTA]
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

argumentos = argparse.ArgumentParser(description=__doc__.split("\n")[0])
argumentos.add_argument("--motor", required=True, choices=["paddle", "indra", "indra-original"])
argumentos.add_argument("--conjunto", required=True, type=Path, help="pasta com as imagens")
argumentos.add_argument("--nome", help="nome do conjunto na saída (padrão: o da pasta)")
argumentos.add_argument("--retificar", action="store_true", help="a entrada é a foto original")
argumentos.add_argument("--threads", type=int, default=1, help="threads do onnxruntime (1 = VPS)")
argumentos.add_argument("--saida", type=Path)
ARGS = argumentos.parse_args()

# O motor e as threads são lidos das variáveis de ambiente quando a API é importada.
os.environ["MINISCAN_MOTOR_OCR"] = "indra" if ARGS.motor == "indra-original" else ARGS.motor
os.environ["MINISCAN_THREADS_ONNX"] = str(ARGS.threads)

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import cv2  # noqa: E402
from app.ocr import MotorOcr, ler_pagina  # noqa: E402
from app.ortografia import corrigir_acentos, vocabulario  # noqa: E402

from comum import SAIDA_PADRAO, gravar_texto  # noqa: E402


def retificar(foto):
    from app.visao.bordas import detectar_cantos
    from app.visao.perspectiva import corrigir_perspectiva

    escala = 1280 / max(foto.shape[:2])
    copia = cv2.resize(foto, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
    cantos, _ = detectar_cantos(copia)
    return corrigir_perspectiva(foto, cantos)


def main() -> None:
    saida = (ARGS.saida or SAIDA_PADRAO) / "leituras" / (ARGS.nome or ARGS.conjunto.name)
    imagens = sorted(
        p for p in ARGS.conjunto.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")
    )
    if ARGS.motor == "indra-original":
        import indra_ocr

        leitor = indra_ocr.load(threads=ARGS.threads, math=False).ocr
    else:
        MotorOcr.obter()
        vocabulario()
    primeira = cv2.imread(str(imagens[0]), cv2.IMREAD_COLOR)
    if ARGS.motor == "indra-original":
        leitor(cv2.cvtColor(primeira, cv2.COLOR_BGR2GRAY))
    else:
        ler_pagina(primeira)  # aquecimento

    variantes: dict[str, dict] = {}
    for caminho in imagens:
        imagem = cv2.imread(str(caminho), cv2.IMREAD_COLOR)
        if ARGS.retificar:
            imagem = retificar(imagem)
        if ARGS.motor == "indra-original":
            inicio = time.perf_counter()
            pagina = leitor(cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY))
            tempo = time.perf_counter() - inicio
            variantes.setdefault("indra-original", {})[caminho.stem] = {
                "texto": pagina.text, "markdown": pagina.markdown, "s": round(tempo, 3)
            }  # fmt: skip
        else:
            for aplanar in (False, True):
                inicio = time.perf_counter()
                leitura = ler_pagina(imagem, aplanar=aplanar, corrigir=False)
                tempo = time.perf_counter() - inicio
                inicio = time.perf_counter()
                corrigido = corrigir_acentos(leitura.texto)
                tempo_dicionario = time.perf_counter() - inicio
                base = ARGS.motor + ("+aplanar" if aplanar else "")
                variantes.setdefault(base, {})[caminho.stem] = {
                    "texto": leitura.texto,
                    "s": round(tempo, 3),
                }
                variantes.setdefault(base + "+dicionario", {})[caminho.stem] = {
                    "texto": corrigido, "s": round(tempo + tempo_dicionario, 3)
                }  # fmt: skip
        print(f"{ARGS.motor} {caminho.stem}: {tempo:.2f} s", flush=True)
    for nome, leituras in variantes.items():
        gravar_texto(saida / f"{nome}.json", json.dumps(leituras, ensure_ascii=False, indent=1))
    print(f"gravado em {saida}", flush=True)


if __name__ == "__main__":
    main()
