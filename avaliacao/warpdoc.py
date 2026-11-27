"""Leitura do WarpDoc pelo caminho da API, para comparar os motores em fotos deformadas.

O WarpDoc tem 1.020 fotos de documentos (artigos, revistas, folhetos, em inglês) tiradas com
celular em 6 tipos de deformação (curved, fold, incomplete, perspective, random e rotate,
170 de cada) e, para cada foto, a versão digital plana do mesmo documento (pasta digital).
O conjunto não vai no repositório; o caminho é um argumento.

Cada foto passa pelo caminho do app: os cantos saem do detector da API, a homografia endireita
a página e o motor lê a página sem e com o aplanamento. A versão digital é lida pelo mesmo
motor, sem retificar: é a referência. A correção de acentos fica desligada, porque o texto é em
inglês (a lista em português trocaria "area" por "área").

Grava <saída>/warpdoc/<motor>.json com, por foto, o texto lido da foto (sem e com aplanar), o
da versão digital e os tempos. Vários processos, cada um com 1 thread do onnxruntime.

Uso (na pasta backend):
  uv run python ../avaliacao/warpdoc.py --warpdoc PASTA --motor indra \
    [--por-tipo 50] [--processos 6]
"""

import argparse
import json
import multiprocessing
import os
import sys
import time
from pathlib import Path

TIPOS = ("curved", "fold", "incomplete", "perspective", "random", "rotate")
_MOTOR = None


def _iniciar(motor: str) -> None:
    os.environ["MINISCAN_MOTOR_OCR"] = motor
    os.environ["MINISCAN_THREADS_ONNX"] = "1"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    global _MOTOR
    from app.ocr import MotorOcr

    MotorOcr.obter()
    _MOTOR = motor


def _ler(tarefa: tuple[str, str, str]) -> tuple[str, dict]:
    chave, foto, digital = tarefa
    import cv2
    from app.ocr import ler_pagina
    from app.visao.bordas import detectar_cantos
    from app.visao.perspectiva import corrigir_perspectiva

    resultado = {}
    imagem = cv2.imread(foto, cv2.IMREAD_COLOR)
    inicio = time.perf_counter()
    escala = 1280 / max(imagem.shape[:2])
    copia = cv2.resize(imagem, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
    cantos, origem = detectar_cantos(copia)
    pagina = corrigir_perspectiva(imagem, cantos)
    resultado["s_retificar"] = round(time.perf_counter() - inicio, 3)
    resultado["cantos_por"] = str(origem)
    for nome, aplanar in (("foto", False), ("foto_aplanada", True)):
        inicio = time.perf_counter()
        resultado[nome] = ler_pagina(pagina, aplanar=aplanar, corrigir=False).texto
        resultado[f"s_{nome}"] = round(time.perf_counter() - inicio, 3)
    inicio = time.perf_counter()
    resultado["digital"] = ler_pagina(
        cv2.imread(digital, cv2.IMREAD_COLOR), aplanar=False, corrigir=False
    ).texto
    resultado["s_digital"] = round(time.perf_counter() - inicio, 3)
    return chave, resultado


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    argumentos.add_argument(
        "--warpdoc", required=True, type=Path, help="pasta com image/ e digital/"
    )
    argumentos.add_argument("--motor", required=True, choices=["indra", "paddle"])
    argumentos.add_argument("--por-tipo", type=int, default=0, help="fotos por tipo (0 = todas)")
    argumentos.add_argument("--processos", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    argumentos.add_argument("--saida", type=Path, default=Path(__file__).resolve().parent / "saida")
    args = argumentos.parse_args()

    destino = args.saida / "warpdoc" / f"{args.motor}.json"
    feitas = json.loads(destino.read_bytes().decode("utf-8")) if destino.is_file() else {}
    tarefas = []
    for tipo in TIPOS:
        fotos = sorted((args.warpdoc / "image" / tipo).glob("*.jpg"))
        if args.por_tipo:
            # Amostra espalhada pelo tipo inteiro (as fotos vêm agrupadas por documento).
            passo = len(fotos) / args.por_tipo
            fotos = [fotos[int(i * passo)] for i in range(args.por_tipo)]
        for foto in fotos:
            chave = f"{tipo}/{foto.stem}"
            if chave not in feitas:
                digital = args.warpdoc / "digital" / tipo / foto.name
                tarefas.append((chave, str(foto), str(digital)))
    print(f"{args.motor}: {len(tarefas)} fotos a ler ({len(feitas)} já lidas)", flush=True)
    contexto = multiprocessing.get_context("spawn")
    with contexto.Pool(args.processos, initializer=_iniciar, initargs=(args.motor,)) as grupo:
        for n, (chave, resultado) in enumerate(grupo.imap_unordered(_ler, tarefas), 1):
            feitas[chave] = resultado
            if n % 20 == 0 or n == len(tarefas):
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(json.dumps(feitas, ensure_ascii=False).encode("utf-8"))
                print(f"{args.motor}: {n}/{len(tarefas)}", flush=True)


if __name__ == "__main__":
    main()
