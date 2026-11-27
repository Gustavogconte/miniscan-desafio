# Dados da correção de acentos

Usados por `app/ortografia.py`. Os dois arquivos são gerados por `scripts/gerar_dados_ortografia.py`, que diz como refazê-los.

`palavras_ptbr.txt.gz` é a lista de palavras do português brasileiro do IME-USP (<https://www.ime.usp.br/~pf/dicios/>, arquivo `br-utf8.txt`), preparada a partir do trabalho de Ricardo Ueda Karpischek para o Dicionário br.ispell e distribuída sob a licença Creative Commons Atribuição 4.0 (CC BY 4.0). A lista foi normalizada em NFC e teve as repetições removidas: são 261.715 palavras. O próprio site avisa que ela pode ter faltas e erros de grafia; um exemplo é não trazer "itens" nem "item", só as formas antigas "ítens" e "ítem". Por isso a correção também aceita a palavra usada pelo menos 3 vezes no corpus abaixo.

`frequencias_wikipedia.txt.gz` traz quantas vezes cada palavra aparece (as que aparecem pelo menos 2 vezes: 47.064 palavras) no texto de 300 artigos destacados da Wikipédia em português, listados em `artigos_wikipedia.txt` (os títulos saíram dos nomes de arquivo do corpus baixado, sem parênteses nem vírgulas), com 12,3 milhões de letras. O texto da Wikipédia é distribuído sob a licença Creative Commons Atribuição-CompartilhaIgual 4.0 (CC BY-SA 4.0); as contagens derivadas seguem a mesma licença. Nenhum dos 12 artigos usados nas páginas de teste da avaliação (`avaliacao/`) entra no corpus.
