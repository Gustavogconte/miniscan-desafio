# Avisos de terceiros

O MiniScan usa modelos e dados de terceiros, cada um com a sua licença. Este arquivo diz quais são, de onde vêm e o que a licença pede.

## Indra OCR 1.2.0 (Datalab)

É o motor padrão de leitura do texto. O código do pacote `indra-ocr` é Apache-2.0 (<https://github.com/datalab-to/indra>). Os pesos dos modelos (<https://huggingface.co/datalab-to/indra-ocr>, revisão `a04fa100e778192aa54d040a983983c6d3ee4ce5`, etiqueta v1.2.0) são distribuídos sob a AI Pubs Open RAIL-M License (Modified), cuja cópia está em `docs/licencas/indra-ocr-pesos.txt`. A API usa três desses modelos (`det.onnx`, `rec.onnx` e `orient.onnx`) e o vocabulário (`meta.json`), baixados por `backend/app/modelos_indra.py`, que confere o SHA-256 de cada arquivo.

A licença libera o uso de pesquisa e o pessoal, que é o caso deste projeto de Iniciação Científica, e restringe o uso por quem teve receita ou investimento acima de US$ 5 milhões no ano anterior (exceto para pesquisa ou uso pessoal) e por quem oferece produto ou serviço que concorre com os da Datalab. Ela pede crédito com link e a cópia da licença junto do texto gerado (o app mostra "Texto lido com o Indra, modelo da Datalab · Licença" onde o texto aparece) e aplica a mesma licença ao texto gerado. No app, os termos de uso (`/termos`) trazem as restrições do Anexo A e são aceitos no cadastro; quem já tinha conta os aceita antes de continuar, e a API recusa as rotas de quem não os aceitou. Quem recebe o modelo, como quem instala o APK offline, também precisa aceitar as restrições (lá, na primeira abertura do app).

Os arquivos dos modelos não são modificados. Na leitura, a API soma uma máscara aos logits do leitor para que ele só escolha letras do português, algarismos e símbolos comuns (`backend/app/motores_ocr.py`).

## PaddleOCR PP-OCRv5 (via RapidOCR)

É o motor de reserva (`MINISCAN_MOTOR_OCR=paddle`). Os modelos e o RapidOCR são Apache-2.0 (<https://github.com/PaddlePaddle/PaddleOCR>, <https://github.com/RapidAI/RapidOCR>).

## DocAligner (DocsaidLab)

Detecta os cantos da folha. Modelo FastViT-SA24 da release 1.1.1, Apache-2.0 (<https://github.com/DocsaidLab/DocAligner>).

## Lista de palavras do português brasileiro (IME-USP)

Usada na correção de acentos. Preparada pelo IME-USP (<https://www.ime.usp.br/~pf/dicios/>) a partir do trabalho de Ricardo Ueda Karpischek para o Dicionário br.ispell, sob a licença Creative Commons Atribuição 4.0 (CC BY 4.0). Está em `backend/app/dados/palavras_ptbr.txt.gz`.

## Frequência de palavras da Wikipédia em português

Usada na correção de acentos. Contagens de palavras de 300 artigos destacados da Wikipédia em português (lista em `backend/app/dados/artigos_wikipedia.txt`), sob a licença Creative Commons Atribuição-CompartilhaIgual 4.0 (CC BY-SA 4.0). Está em `backend/app/dados/frequencias_wikipedia.txt.gz`.
