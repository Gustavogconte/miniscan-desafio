"""Modelos do Indra OCR 1.2.0 (Datalab) usados pela API, baixados do Hugging Face.

A API usa só três modelos do Indra, mais o vocabulário (``meta.json``): o detector de
linhas (``det.onnx``), o leitor latino (``rec.onnx``) e o classificador de orientação da
página (``orient.onnx``), uns 6 MB no total. Os outros modelos do pacote (modelo de
linguagem, classificador de escrita, leitor de letra de mão, ordem de leitura e tabelas)
não mudaram o texto nos testes, depois de aplanar a página (docs/avaliacao-ocr.md), e
ficam de fora: são uns 80 MB a menos.

Os pesos têm licença própria, OpenRAIL-M modificada (cópia em docs/licencas/), que pede
crédito com link e a cópia da licença junto do texto gerado. O ``LICENSE`` do repositório
do modelo vem junto com os modelos.

Uso: ``python -m app.modelos_indra`` (baixa o que faltar, confere o SHA-256 e testa a carga).
"""

import hashlib
import shutil
import urllib.request
from pathlib import Path

REPOSITORIO = "datalab-to/indra-ocr"
# Commit do Hugging Face com a etiqueta v1.2.0: a URL por commit não muda de conteúdo.
REVISAO = "a04fa100e778192aa54d040a983983c6d3ee4ce5"
ARQUIVOS = {
    "det.onnx": "f2bd4cba23e9c328cf7ec824634e423e191a2c6aacbbf35c62bd79dd70f62f59",
    "rec.onnx": "f70335cbbe4162130a414d6c360857f05b6380d4f9af5d8980685508be7bb0f7",
    "orient.onnx": "20eaf670f55a7cf9facfe1bdd6c7b8e40be75bbf4d48a3df43f66aa3bbd874fd",
    "meta.json": "8c28c6f0aeb81fa23b39ba4e5a89279a19755719fde5b948e0c8dacd71700115",
    "LICENSE": "b6be9042dce439368b606444256cd97624a97c67dfae33957b87c3a0b461ae03",
}
PASTA_MODELOS = Path(__file__).resolve().parents[1] / "modelos" / "indra"


def _sha256(caminho: Path) -> str:
    resumo = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1 << 20), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def url_do_arquivo(nome: str) -> str:
    return f"https://huggingface.co/{REPOSITORIO}/resolve/{REVISAO}/{nome}"


def modelos_presentes() -> bool:
    """Todos os arquivos existem (o conteúdo é conferido no download, não a cada subida)."""
    return all((PASTA_MODELOS / nome).is_file() for nome in ARQUIVOS)


def baixar_modelos() -> Path:
    """Baixa o que faltar ou não conferir com o SHA-256, e devolve a pasta dos modelos."""
    PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
    for nome, esperado in ARQUIVOS.items():
        destino = PASTA_MODELOS / nome
        if destino.is_file() and _sha256(destino) == esperado:
            continue
        parcial = destino.with_name(destino.name + ".parcial")
        url = url_do_arquivo(nome)
        with urllib.request.urlopen(url, timeout=60) as resposta, parcial.open("wb") as arquivo:
            shutil.copyfileobj(resposta, arquivo)
        if _sha256(parcial) != esperado:
            parcial.unlink()
            raise RuntimeError(f"O arquivo baixado de {url} não confere com o SHA-256.")
        parcial.replace(destino)
    return PASTA_MODELOS


if __name__ == "__main__":
    print(f"Modelos do Indra em {baixar_modelos()}")
    from app.motores_ocr import criar_motor

    criar_motor("indra", threads=1)
    print("Modelos carregados.")
