# Avaliação do OCR do MiniScan

Scripts, gabaritos e resultados da comparação entre os motores de leitura do texto (PP-OCRv5 e Indra OCR) e dos ajustes da leitura (página aplanada, ordem de linhas da API e correção de acentos). A análise está em `docs/avaliacao-ocr.md`; aqui fica como refazer cada número. Todos os scripts rodam com o ambiente do backend e chamam o próprio código da API (`app.ocr.ler_pagina`), então medem exatamente o que o app usa.

## Conjuntos

| Conjunto | Páginas | Gabarito | De onde vem |
|---|---|---|---|
| `sinteticas` | 8 | texto conhecido | gerado por `gerar_paginas.py` (parágrafos de documento escritos para o teste) |
| `tabelas` | 4 | texto e células | gerado por `gerar_paginas.py` |
| `fotos_simuladas` | 12 | texto conhecido | gerado a partir dos artigos em `dados/wikipedia/`, imitando a foto do celular |
| `fotos_dificeis` | 12 | texto conhecido | o mesmo, com a folha mais longe, mais desfoque, ruído alisado e JPEG forte |
| `edital` | 2 | conferido na imagem (`gabaritos/edital/`) | fotos reais de um edital público do Município de Santa Helena (PR), do autor, fora do repositório |
| `fotos_privadas` | 14 | sem gabarito (referência: o PP-OCRv5) | fotos reais do autor, com dados pessoais: fora do repositório, só números agregados |
| WarpDoc | 1.020 | versão digital plana de cada foto | conjunto público de fotos de documentos deformados (Xue et al., CVPR 2022, arXiv:2203.09910), fora do repositório |

Os artigos de `dados/wikipedia/` são da Wikipédia em português (CC BY-SA 4.0), baixados em 27/11/2026; o de "Imposto de renda no Brasil" veio vazio e ficou de fora. O gerador usa as fontes do Windows e sementes fixas: o mesmo comando gera as mesmas páginas.

## Como refazer

Na pasta `backend`, com os modelos baixados (`uv run python -m app.modelos_indra` e `uv run python -m app.visao.docaligner`):

```
uv run python ../avaliacao/gerar_paginas.py
uv run python ../avaliacao/ler.py --motor indra --conjunto ../avaliacao/saida/conjuntos/sinteticas
uv run python ../avaliacao/ler.py --motor paddle --conjunto ../avaliacao/saida/conjuntos/sinteticas
uv run python ../avaliacao/ler.py --motor indra-original --conjunto ../avaliacao/saida/conjuntos/sinteticas
uv run python ../avaliacao/avaliar.py
```

O `ler.py` roda o mesmo para cada conjunto (`tabelas`, `fotos_simuladas`, `fotos_dificeis`); para fotos originais, como as do edital, use `--retificar`, que passa pela detecção de cantos e pela homografia da API. Cada motor lê cada página sem e com o aplanamento, e cada leitura sai sem e com a correção de acentos: são quatro variantes por motor. O `indra-original` é o Indra como vem no pacote, com todos os modelos e a ordem de leitura dele, e baixa os modelos do Hugging Face na primeira vez. O tempo é medido com 1 thread do onnxruntime, como na VPS; rode um motor de cada vez, para os tempos não disputarem o processador.

Para o WarpDoc (o caminho da pasta é o argumento; a amostra estratificada usa 50 fotos por tipo de deformação):

```
uv run python ../avaliacao/warpdoc.py --warpdoc C:\Users\conte\Downloads\WarpDoc\WarpDoc --motor indra --por-tipo 50
uv run python ../avaliacao/warpdoc.py --warpdoc C:\Users\conte\Downloads\WarpDoc\WarpDoc --motor paddle --por-tipo 50
uv run python ../avaliacao/avaliar_warpdoc.py
```

O `avaliar_warpdoc.py` mede cada foto uma vez e agrupa as medidas por tipo de deformação, por todas as fotos e pelas fotos em que a detecção de cantos achou a folha ou não (sem ela, a página lida é a moldura padrão da foto, que no app a pessoa ajusta à mão).

As imagens geradas e as leituras ficam em `avaliacao/saida/`, fora do git. As tabelas saem em `avaliacao/resultados/`, uma por conjunto, em Markdown e em JSON.

## Medidas

O erro por caractere (CER) é a distância de edição entre o texto lido e o gabarito, dividida pelo tamanho do gabarito, com os dois textos normalizados do mesmo jeito (`comum.py`) e na ordem em que saem: uma linha fora do lugar conta como erro. As palavras acentuadas certas contam, das palavras do gabarito com acento e pelo menos 3 letras, quantas aparecem iguais no texto lido, sem olhar a ordem; as que aparecem só com outro acento ou sem acento vão entre parênteses. Nas fotos pessoais, que não têm gabarito, a referência é a leitura do PP-OCRv5 sem ajustes. No WarpDoc, a referência é a leitura da versão digital plana, pelos dois motores, para nenhum ganhar só por concordar consigo mesmo.
