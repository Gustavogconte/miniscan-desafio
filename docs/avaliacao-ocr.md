# Avaliação do OCR do MiniScan: PP-OCRv5, Indra OCR e os ajustes da leitura

Este documento reúne a comparação dos motores de leitura do texto do MiniScan e dos ajustes que entraram no caminho da leitura, com o método, os conjuntos de teste, os resultados e as limitações. É a base do artigo sobre o projeto. Os scripts, os gabaritos e as tabelas de resultado estão em `avaliacao/` (ver `avaliacao/README.md`, que diz como refazer cada número); a configuração adotada está em `backend/app/ocr.py`, `backend/app/motores_ocr.py`, `backend/app/visao/aplanar.py` e `backend/app/ortografia.py`.

## 1. Contexto

O MiniScan fotografa um documento com o celular, acha os cantos da folha, endireita a página com uma homografia de 4 pontos e lê o texto (OCR) em português. A leitura roda em dois lugares: na API em Python, numa VPS de 1 CPU e 1 GB de memória, e no APK offline, num motor nativo em Kotlin que reproduz a API com o mesmo OpenCV e o mesmo onnxruntime. Até 27/11/2026 o motor era o PaddleOCR PP-OCRv5 latino (detector "mobile" e leitor latino, via RapidOCR 3.10), que lê bem, mas leva de 13 a 25 s numa página densa com 1 thread. O Indra OCR 1.2.0, da Datalab, anuncia leitura rápida em CPU, ordem de leitura e tabelas. A pergunta desta avaliação é se o Indra pode substituir o PP-OCRv5 no MiniScan sem perder qualidade em português, e o que precisa ser feito em volta dele para isso.

## 2. Os motores

O **PP-OCRv5** (Baidu/PaddlePaddle) roda pelo RapidOCR 3.10 no onnxruntime: um detector de texto DB que devolve quadriláteros girados e um leitor CTC de 48 px de altura com o alfabeto latino. São 12,7 MB de modelos, com licença Apache-2.0.

O **Indra OCR 1.2.0** (Datalab) é um pacote Python sobre o onnxruntime, com vários modelos pequenos: um detector de linhas que devolve caixas retas (sem giro) a partir de uma cópia da página com 1.024 px no lado maior; um classificador de orientação da página; um classificador de escrita que manda cada linha para o leitor do seu grupo (latino, CJK, escritas da direita para a esquerda e um leitor "mundo" para as demais), mais um classificador e um leitor de letra de mão; leitores CTC que leem a linha com 32 px de altura numa janela de 3 linhas (a linha e a página acima e abaixo); um modelo de linguagem de 5-gramas de tokens para as linhas de leitura duvidosa; um modelo de ordem de leitura e de layout; e modelos de estrutura de tabela, que devolvem as tabelas em HTML. O vocabulário do leitor latino tem 1.697 classes (latino estendido, grego, cirílico e comandos LaTeX). O código é Apache-2.0; os pesos têm licença AI Pubs Open RAIL-M (Modified), que libera pesquisa e uso pessoal (seção 8).

## 3. O caminho da leitura adotado

A configuração final (`backend/app/ocr.py`, `ler_pagina`) tem quatro passos depois da homografia:

1. **Aplanar a página** (`backend/app/visao/aplanar.py`). A homografia endireita a folha plana; com a folha curvada, as linhas saem inclinadas, e a inclinação muda de cima para baixo (numa foto real, 1,9° no alto e 0,7° embaixo). A página é dividida em 6 faixas horizontais com 1/4 de sobreposição; em cada faixa, num mapa de tinta (o papel estimado por uma dilatação de 15 × 15 px menos a imagem, dividido por 60 e limitado a [0, 1]) reduzido a 800 px de largura, a inclinação é o ângulo, de −3° a 3° em passos de 0,1°, que maximiza a soma dos quadrados do perfil horizontal da tinta depois de um cisalhamento por esse ângulo. Os ângulos das faixas são interpolados por altura, e cada linha da imagem é desinclinada pelo seu ângulo num cisalhamento vertical (um `cv2.remap` com interpolação cúbica). Uma página com todos os ângulos abaixo de 0,05° volta sem mudança. O custo é de cerca de 0,3 s por página.
2. **Ler com o motor** (`backend/app/motores_ocr.py`). O Indra roda com só três modelos: o detector de linhas, o leitor latino e o classificador de orientação, mais o vocabulário (cerca de 6 MB, contra 12,7 MB do PP-OCRv5). O leitor só pode escolher letras do português, algarismos e símbolos comuns: as outras 1.545 classes recebem −10⁴ nos logits antes da decodificação gulosa do CTC. Ficam de fora o modelo de linguagem, o classificador de escrita, o leitor de letra de mão e os modelos de ordem e de tabela (seção 6.6 mostra que, com a página aplanada, nenhum deles mudou o texto).
3. **Ordenar as linhas** com a regra que a API já usava (`agrupar_em_linhas`): caixas com centro vertical a menos de meia altura mediana uma da outra formam uma linha, e dentro dela a ordem é pela borda esquerda. Ela substitui o modelo de ordem do Indra, que embaralhou parágrafos em páginas de uma coluna.
4. **Corrigir os acentos com cautela** (`backend/app/ortografia.py`). Só muda a palavra que não existe (fora de uma lista de 261.715 palavras do português brasileiro e das palavras usadas pelo menos 3 vezes em 300 artigos da Wikipédia), e só nos acentos: se uma forma com outros acentos existe, a palavra vira essa forma (a que mantém mais letras iguais e, no empate, a mais frequente). Palavra toda em maiúsculas e sem acento fica como está, porque nomes em RG e CNH e campos de formulário vêm assim.

O PP-OCRv5 continua disponível como reserva (`MINISCAN_MOTOR_OCR=paddle`), com os mesmos passos 1, 3 e 4.

## 4. Conjuntos de teste

| Conjunto | Páginas | Gabarito | Descrição |
|---|---|---|---|
| Sintéticas | 8 | texto conhecido | parágrafos de documento escritos para o teste (atas, editais, valores, datas, nomes acentuados), em 8 combinações de fonte, corpo (7 a 12 pt), resolução (200 ou 300 dpi) e inclinação (até 0,7°), com luz desigual, desfoque, ruído e JPEG 88 |
| Tabelas | 4 | texto e células | duas tabelas (notas de alunos e orçamento), com grade e só com colunas alinhadas, a mesma degradação |
| Fotos simuladas | 12 | texto conhecido | texto de 11 artigos da Wikipédia em português sobre assuntos de documento, em 12 combinações de fonte e corpo, "fotografado": folha em perspectiva sobre a mesa num quadro de 12 MP, luz desigual, sombra, desfoque, ruído, reforço de nitidez do celular e JPEG, endireitada pelos cantos conhecidos |
| Fotos difíceis | 12 | texto conhecido | o mesmo, com a folha mais longe (letra de 18 a 25 px), mais desfoque, ruído alisado como o do celular e JPEG mais forte |
| Edital | 2 | conferido na imagem | duas fotos reais (iPhone, 12 MP) de páginas de um edital do Município de Santa Helena (PR), com texto denso, negrito, uma tabela e a folha curvada; gabarito montado linha a linha na imagem ampliada (63 e 62 linhas, ~10.300 letras, 266 palavras acentuadas), só com o corpo do documento |
| Fotos pessoais | 14 | sem gabarito | fotos reais de documentos do autor (contas, contratos, notas fiscais, RG e CNH); a referência é a leitura do PP-OCRv5; só números agregados, porque há dados pessoais |
| WarpDoc | 1.020 (amostra de 300) | versão digital plana | conjunto público (Xue et al., CVPR 2022) de fotos de documentos em inglês em 6 tipos de deformação: curvada, dobrada, incompleta, perspectiva, amassada e girada |

As fotos simuladas foram feitas porque as páginas sintéticas limpas não reproduziam a perda de acentos que o Indra mostrava nas fotos reais. Elas ficaram mais fáceis do que as fotos reais: na média das linhas, o Indra lê as simuladas com confiança de 0,99, e as reais com 0,91 (27% das linhas abaixo de 0,9). O conjunto difícil fecha parte dessa distância. Os artigos da Wikipédia usados nas páginas de teste ficaram fora de qualquer dicionário ou modelo treinado nesta avaliação.

## 5. Medidas e protocolo

O **erro por caractere** (CER) é a distância de edição entre o texto lido e o gabarito, dividida pelo tamanho do gabarito, com o texto na ordem em que sai: uma linha fora do lugar conta como erro, porque é o texto que a pessoa copia. Antes de comparar, os dois textos passam pela mesma normalização: NFC, travessão e meia-risca viram hífen, aspas curvas viram retas, o sinal de grau vira o ordinal (º) e os espaços se juntam num só, trocas que a imagem não distingue. As **palavras acentuadas certas** contam, das palavras do gabarito com acento e pelo menos 3 letras, quantas aparecem iguais no texto lido (por saco de palavras, sem olhar a ordem); as que aparecem só com outro acento ou sem acento são contadas à parte. As **palavras certas** são a mesma conta para todas as palavras. Nas fotos pessoais, sem gabarito, conta-se quantas das palavras acentuadas válidas que o PP-OCRv5 leu a variante também leu, e quantas ela leu com acento onde ele leu sem. No WarpDoc, cada foto passa pelo caminho do app (cantos, homografia, aplanar e OCR) e é comparada com a leitura da versão digital plana do mesmo documento, pelos dois motores, para nenhum ganhar só por concordar consigo mesmo; além do CER, conta-se a fração das palavras da referência que aparecem na leitura, sem olhar a ordem, porque em páginas de duas colunas deformadas a ordem das linhas muda mesmo com as letras certas.

Os tempos são medidos num notebook (Windows 11, 12 threads lógicas) com 1 thread do onnxruntime, como na VPS, um motor de cada vez e, nas comparações finais, na mais rápida de duas rodadas: medidas feitas ao mesmo tempo que outros processos saíram até 2 vezes mais lentas e chegaram a sugerir ganhos que não existiam. No APK, os tempos são do emulador (seção 7).

## 6. Resultados

As tabelas completas, com as nove variantes de cada conjunto (cada motor sem e com aplanar e sem e com a correção de acentos), estão em `avaliacao/resultados/`. Aqui ficam as que respondem às perguntas da avaliação: o caminho de antes (PP-OCRv5), o PP-OCRv5 com os ajustes novos, o Indra como vem no pacote, o Indra na configuração da API sem os ajustes e o caminho adotado (Indra com a página aplanada, a ordem da API e a correção de acentos). Os tempos destas tabelas saíram de leituras feitas em sequência, sem isolar a máquina, e servem só de ordem de grandeza; a comparação de tempo está na seção 6.7.

### 6.1 Páginas sintéticas e tabelas

| Variante | Sintéticas: erro por caractere | Sintéticas: acentuadas certas | Tabelas: erro por caractere | Tabelas: células no lugar |
|---|---|---|---|---|
| PP-OCRv5 (caminho de antes) | 0,11% | 98,5% | 0,04% | não monta tabela |
| PP-OCRv5 + aplanar + dicionário | 0,07% | 99,5% | 0,00% | não monta tabela |
| Indra como vem | 10,37% | 98,8% | 2,60% | 157 de 158 |
| Indra na configuração da API | 0,11% | 98,8% | 0,15% | não monta tabela |
| Indra + aplanar + dicionário (adotado) | 0,09% | 99,4% | 0,15% | não monta tabela |

Nas páginas limpas, os dois motores leem praticamente igual. O erro alto do Indra como vem é de ordem: o modelo de ordem de leitura dele embaralhou os parágrafos em duas das oito páginas, de uma coluna só; com a ordem da API, o mesmo texto sai com 0,11%. Nas tabelas, o Indra como vem é o único que devolve a tabela montada (157 das 158 células na linha e na coluna certas), e essa é a capacidade que a configuração adotada deixa de lado; o texto das células sai inteiro nos dois motores (158 de 158).

### 6.2 Páginas que imitam a foto do celular

| Variante | Simuladas: erro | Simuladas: acentuadas certas | Difíceis: erro | Difíceis: acentuadas certas |
|---|---|---|---|---|
| PP-OCRv5 (caminho de antes) | 0,05% | 99,6% | 0,19% | 95,5% |
| PP-OCRv5 + aplanar + dicionário | 0,07% | 99,2% | 0,14% | 97,7% |
| Indra como vem | 0,03% | 99,4% | 0,12% | 96,0% |
| Indra na configuração da API | 0,03% | 99,5% | 0,11% | 96,2% |
| Indra + aplanar + dicionário (adotado) | 0,04% | 99,2% | 0,07% | 97,9% |

Nas simuladas, todos ficam abaixo de 0,1%; a pequena perda do dicionário vem das grafias fora do padrão do próprio texto da Wikipédia ("algarísmos", "autónomos"), que ele leva para a forma brasileira. Nas difíceis, o Indra erra menos que o PP-OCRv5 (0,11% contra 0,19%), e o dicionário recupera cerca de metade das acentuadas perdidas nos dois motores. Nessas páginas a inclinação é a mesma em toda a folha, e aplanar não muda nada.

### 6.3 Fotos reais com gabarito (edital)

| Variante | Erro por caractere | Acentuadas certas | Palavras certas |
|---|---|---|---|
| PP-OCRv5 (caminho de antes) | 2,18% | 98,5% | 99,6% |
| PP-OCRv5 + aplanar + dicionário | 0,36% | 98,1% | 99,5% |
| Indra como vem | 4,49% | 82,3% | 91,8% |
| Indra na configuração da API, sem aplanar | 8,69% | 82,3% | 91,5% |
| Indra + aplanar | 0,27% | 94,0% | 98,5% |
| Indra + aplanar + dicionário (adotado) | 0,17% | 97,4% | 99,2% |

É o conjunto que mais separa as variantes, porque a folha está curvada (as linhas descem 1,9° no alto da segunda página e 0,7° embaixo). Sem aplanar, o PP-OCRv5 lê as letras bem, mas a ordem das linhas sai trocada na parte curvada; o Indra recorta cada linha num retângulo reto e perde o fim das linhas mais tortas, e as caixas retas dele, mais altas que a letra numa página torta, fazem a regra de linhas da API juntar linhas vizinhas (8,69%, pior que a ordem do próprio Indra). Com a página aplanada, os dois caem abaixo de 0,4%, e o adotado fica com 0,17%. O PP-OCRv5 ainda lê pedaços da folha dobrada que invade o canto da foto e do texto vertical da margem, que contam como erro contra o gabarito (só o corpo do documento); o Indra não lê essas áreas. O PP-OCRv5 continua melhor nos acentos (98,1% contra 97,4%).

### 6.4 Fotos reais sem gabarito

| Variante | Palavras na lista de palavras | Acentuadas iguais às do PP-OCRv5 | Acento onde o PP-OCRv5 leu sem |
|---|---|---|---|
| PP-OCRv5 (referência) | 82,7% | 554 de 554 | 0 |
| PP-OCRv5 + aplanar + dicionário | 82,9% | 553 de 554 | 4 |
| Indra como vem | 79,3% | 471 de 554 | 11 |
| Indra na configuração da API | 79,1% | 471 de 554 | 9 |
| Indra + dicionário | 80,6% | 506 de 554 | 8 |
| Indra + aplanar | 81,4% | 511 de 554 | 8 |
| Indra + aplanar + dicionário (adotado) | 82,2% | 532 de 554 | 7 |

Nas 14 fotos pessoais, o adotado lê 96% das palavras acentuadas que o PP-OCRv5 lê, contra 85% do Indra como vem; aplanar e o dicionário somam os ganhos. A referência também erra (no conjunto difícil, o PP-OCRv5 acerta 95,5% das acentuadas), então a diferença que sobra é uma cota superior da desvantagem do Indra.

### 6.5 WarpDoc

Das 1.020 fotos, entraram as 50 primeiras de cada tipo de deformação, 300 no total. Cada motor leu cada foto pelo caminho do app, sem a correção de acentos (o texto é em inglês), em 6 processos simultâneos com 1 thread cada. A tabela usa como referência a leitura da versão digital pelo PP-OCRv5; com a referência do Indra, os números mudam até 1,2 ponto nas palavras recuperadas e 2,1 pontos no erro por caractere, sem inverter nenhuma comparação. As falhas são as fotos em que a leitura recuperou menos de 10% das palavras da referência.

| Página aplanada | Fotos | PP-OCRv5: erro por caractere | PP-OCRv5: palavras recuperadas | PP-OCRv5: falhas | Indra: erro por caractere | Indra: palavras recuperadas | Indra: falhas |
|---|---|---|---|---|---|---|---|
| Curvada | 50 | 36,2% | 76,7% | 3 | 46,4% | 55,1% | 8 |
| Dobrada | 50 | 55,7% | 53,3% | 5 | 66,4% | 32,9% | 16 |
| Incompleta | 50 | 28,6% | 89,4% | 1 | 37,7% | 69,2% | 3 |
| Perspectiva | 50 | 21,7% | 87,5% | 1 | 29,7% | 71,4% | 5 |
| Amassada | 50 | 54,2% | 56,4% | 3 | 65,8% | 32,3% | 10 |
| Girada | 50 | 21,3% | 89,6% | 2 | 24,0% | 80,1% | 2 |
| Todas | 300 | 36,1% | 75,7% | 15 | 44,8% | 57,0% | 44 |
| Folha achada pelos cantos | 210 | 31,4% | 79,2% | 13 | 37,2% | 65,0% | 22 |
| Folha não achada | 90 | 46,5% | 68,2% | 2 | 61,3% | 40,1% | 22 |

Os erros por caractere são altos para os dois motores porque a referência é a leitura de outra imagem (a versão digital, com outro recorte e às vezes outra ordem de colunas) e porque a ordem do texto conta; servem para comparar motores e ajustes, não como medida absoluta. As palavras recuperadas, que não olham a ordem, mostram a diferença com mais clareza: o PP-OCRv5 recupera 75,7% das palavras, e o Indra, 57,0%. A diferença é menor nas fotos giradas (80% contra 90%) e em perspectiva (71% contra 88%) e maior nas dobradas e amassadas (33% e 32% contra 53% e 56%), em que as linhas deixam de ser retas.

Metade das falhas do Indra (22 de 44) está nas 90 fotos em que a detecção de cantos não achou a folha; nelas, o PP-OCRv5 falha em 2. Sem a folha, a página lida é a foto inteira, com a folha pequena, girada ou em perspectiva no meio do fundo (parede, chão, uma chapa furada). O Indra reduz a página a 1.024 px no lado maior para achar as linhas e usa caixas retas, então perde as linhas pequenas e inclinadas e acha "linhas" na textura do fundo; o PP-OCRv5 procura as linhas na resolução da foto e com caixas giradas. No app, quando a folha não é achada, a pessoa ajusta os cantos à mão antes da leitura, o que esta medida não reproduz. Com a folha achada, a diferença cai, mas continua: 65,0% contra 79,2% das palavras. Em 13 fotos em que só o Indra falhou, duas mudanças foram testadas e ficaram de fora: tirar o filtro de confiança das linhas não ajudou, porque as linhas descartadas eram ruído, e procurar as linhas a 2.048 px ajudou em algumas (de 4% para 34% das palavras numa foto sem a folha achada) e piorou em outras.

Aplanar baixou o erro por caractere dos dois motores (Indra: de 47,1% para 44,8%; PP-OCRv5: de 36,7% para 36,1%), mais nas fotos curvadas e em perspectiva (Indra: de 51,1% para 46,4% e de 33,7% para 29,7%), sem mudar as palavras recuperadas: ele acerta a ordem das linhas, não a leitura das letras. Nas dobradas e amassadas, quase não muda nada (seção 10).

Só o OCR, sem a detecção de cantos e a homografia (iguais para os dois), levou em média 56,4 s por foto com o PP-OCRv5 e 3,0 s com o Indra, com a página aplanada: cerca de 19 vezes menos. As páginas chegam a 2.250 × 3.000 px, com texto denso em duas colunas, e os tempos absolutos ficam acima dos da seção 6.7 porque os 6 processos disputam a máquina.

O WarpDoc mostra o limite do caminho adotado: em documentos muito deformados ou com a folha mal recortada, o Indra recupera bem menos texto que o PP-OCRv5, enquanto nos conjuntos das seções 6.1 a 6.4, de folhas planas ou pouco curvadas, em português, a diferença é pequena. Isso reforça manter o PP-OCRv5 de reserva na API e aponta trabalhos futuros: caixas giradas ou uma segunda busca de linhas em resolução maior quando a página é grande e o detector acha poucas linhas, e um modelo que desentorte a página antes da leitura.

### 6.6 O que cada ajuste faz e o que ficou de fora do Indra

Num experimento anterior, com as mesmas páginas e o Indra lendo a página aplanada, com a ordem da API e o dicionário, tirar o modelo de linguagem, o classificador de escrita e o leitor de letra de mão praticamente não mudou as medidas: 0,14% de erro nas sintéticas, 0,05% nas simuladas, 0,09% nas difíceis e 0,16% no edital, com ou sem eles, e de 531 a 533 das 554 acentuadas nas fotos pessoais. Os três ajustes têm papéis separados. A ordem da API corrige a ordem (sintéticas: de 10,4% para 0,11%). O aplanamento corrige a folha curvada e é o que mais pesa nas fotos reais (edital: de 4,5% para 0,27%). O dicionário recupera acentos (difíceis: de 96,2% para 97,9% das acentuadas; fotos pessoais: de 511 para 532). O alfabeto do português quase não muda o texto, porque só 3 dos 56 erros de acento do Indra nas fotos reais eram letras de outra língua. Outras tentativas não entraram: procurar as linhas numa cópia de 2.048 px ajudou só sem aplanar; o leitor de letra de mão em todas as linhas piorou acentos e tabelas; e um modelo de linguagem em português, treinado em 12 milhões de letras da Wikipédia no formato do Indra, piorou a leitura (com o peso padrão, as acentuadas certas caíram para 97,5% nas simuladas).

### 6.7 Tempo

| Medida (1 thread, notebook, mais rápida de duas rodadas) | PP-OCRv5 | Indra adotado |
|---|---|---|
| Página densa do edital (2.068 × 2.952 px): leitura | 23,2 a 26,3 s | 1,35 a 1,45 s |
| Aplanar a página | 0,27 a 0,41 s | 0,27 s |
| Ordem das linhas e correção de acentos | — | 2 ms |
| Total por página | 23,6 a 26,5 s | 1,6 a 1,7 s |

O Indra adotado é cerca de 15 vezes mais rápido. A leitura das linhas é de 85% a 90% do tempo dele; a detecção e a orientação, o resto. Sem os modelos de ordem e de tabela, cada página economiza de 30 a 50 ms, e até uns 250 ms nas páginas com tabela.

Na imagem Docker da API, limitada a 1 CPU e 1 GB de memória como na VPS, a página densa real usada na paridade do APK (1.912 × 2.723 px, 66 linhas) levou de 2,8 a 6,4 s por leitura, conforme a carga do notebook, que rodava também o emulador, com o texto idêntico ao da API fora do contêiner e 342 MB de memória no contêiner. A medida na própria VPS ainda falta.

## 7. O motor no APK

O APK offline (a cópia `miniscan-android-offline`) faz o mesmo caminho da API num motor nativo em Kotlin, com o OpenCV 5.0.0 e o onnxruntime 1.32.0 da API, os mesmos três modelos do Indra e os mesmos dados do dicionário; o PP-OCRv5 saiu do APK. O port tem 1.341 linhas de Kotlin novas ou reescritas (o pacote do Indra inteiro tem cerca de 5.700 linhas de Python; ficaram de fora os modelos de linguagem, de ordem e de tabela). Ele foi conferido contra o `ler_pagina` da API: nas 8 páginas sintéticas de teste e numa página densa real do edital, o texto e o nome sugerido saem idênticos, sem nenhum caractere de diferença, e a correção de acentos dá o mesmo resultado em 10.509 palavras.

A paridade exata exigiu reproduzir cada detalhe numérico do numpy: o arredondamento do meio para o par, as contas em float32 (NEP 50) e a fórmula do `np.interp`. Ela também levou a duas mudanças na própria API, que só tocam arredondamentos e empates: a soma do perfil do aplanamento passou a float64, porque em float32 o resultado dependia da ordem das somas, e as linhas do Indra passaram a ser ordenadas por topo e esquerda antes do agrupamento, que desempata pela ordem de entrada. No Android, a soma do perfil num laço em Kotlin levava 22 s na página densa real; com o `Core.reduce` do OpenCV, de 0,5 a 1,6 s.

| Medida no emulador (4 threads, motor aquecido, 3 rodadas) | PP-OCRv5 nativo | Indra adotado |
|---|---|---|
| Carta (1.240 × 1.754 px, 15 linhas) | 3,5 a 4,8 s | 1,0 a 2,2 s |
| Página densa sintética (1.240 × 1.754 px, 56 linhas) | 10 a 12 s | 2,6 a 4,1 s |
| Página densa real (1.912 × 2.723 px, 66 linhas) | 14 a 18 s | 4,6 a 7,5 s |
| Memória do processo de teste | ~140 MB | 170 a 260 MB |
| APK de produção (só arm64-v8a) | 83,0 MB | 77,2 MB |

O emulador (Android 15, x86_64, 4 núcleos) roda no mesmo notebook da seção 5, e os tempos variam muito de uma rodada para outra: uma rodada com outros processos ativos deu 13,7 s na página densa sintética e ficou de fora. No emulador, o Indra é de 2 a 4 vezes mais rápido, menos que as 15 vezes do notebook com 1 thread. Com 4 threads, as convoluções grandes do PP-OCRv5 se dividem melhor que os modelos pequenos do Indra: com 1 thread, o Indra leva 7,9 s na página densa real; com 4, 5,5 s. A primeira leitura depois de criar o motor custa de 1,1 a 2,2 vezes a segunda. As opções das sessões foram comparadas de novo para o Indra: deixar as threads girando à espera de trabalho piorou (até 1,8 vez mais lento na página densa real), e o reservatório de memória do onnxruntime levou o processo de 250 para 767 MB, porque cada lote de linhas tem outra largura; ficaram as opções de antes (4 threads, sem girar, sem reservatório). A memória sobe uns 30 MB com o dicionário e mais nas páginas de muitas linhas. A carga do motor leva de 2,3 a 3,8 s, quase toda no dicionário (261.715 palavras), e acontece em segundo plano quando o app abre a câmera ou a galeria. Um atalho na carga (palavra só com letras ASCII não tem acento, então a normalização NFD fica para 26% delas) baixou o passo que procura as acentuadas de 1,9 a 2,1 s para 0,7 a 0,8 s em duas de três rodadas, com o mesmo resultado. Faltam as medidas num celular de verdade e as do app inteiro, com a WebView.

## 8. Licença

Os pesos do Indra são distribuídos sob a AI Pubs Open RAIL-M License (Modified), cuja cópia está em `docs/licencas/indra-ocr-pesos.txt`. Ela libera o uso de pesquisa e o pessoal, restringe o uso por quem teve receita ou investimento acima de US$ 5 milhões (fora pesquisa e uso pessoal) e por quem oferece produto que concorre com os da Datalab, aplica a mesma licença ao texto gerado e pede crédito com link e cópia da licença junto desse texto. Quem recebe o modelo, como quem instala o APK, precisa aceitar as restrições de uso num termo. O MiniScan é um projeto de Iniciação Científica: o crédito aparece no app onde o texto lido é mostrado, a cópia da licença é publicada com o app, e os termos de uso do app (`/termos`), com as restrições da licença, são aceitos no cadastro e, por quem já tinha conta, antes de continuar (`AVISOS-DE-TERCEIROS.md`).

## 9. Histórico das decisões

Em 26/11/2026, a primeira comparação (página sintética e fotos reais) mostrou o Indra de 7 a 13 vezes mais rápido que o PP-OCRv5 e capaz de montar tabelas (157 de 158 células no lugar), mas com dois problemas: o modelo de ordem embaralhou os parágrafos em 2 das 8 páginas sintéticas (erro por caractere de 10,4%, contra 0,16% só na leitura) e, nas fotos reais, ele leu só 467 das 554 palavras acentuadas que o PP-OCRv5 leu. A decisão foi manter o PP-OCRv5.

Em 27/11, a pergunta passou a ser se informação de fora melhoraria o Indra. A ordem de linhas da API resolveu o embaralhamento. O alfabeto do português ajudou pouco nos acentos, porque quase todos os erros eram acento que faltava (41 casos) ou outro acento do português (12), e só 3 eram letras de outra língua. Um modelo de linguagem de 5-gramas de letras em português, treinado em 12 milhões de letras de artigos da Wikipédia no formato do Indra, piorou a leitura: confiante demais, "corrigia" siglas, nomes e números. O modelo de linguagem do próprio Indra aplicado a toda linha melhorou as fotos reais, mas piorou as páginas com gabarito e deixou a leitura 45% mais lenta. A correção de acentos por dicionário foi o que mais ajudou, com a regra das maiúsculas (sem ela, punha uns 45 acentos onde o documento não tinha).

No mesmo dia, o gabarito das duas fotos do edital mostrou a causa principal dos erros do Indra nas fotos reais: a folha curvada. Aplanar a página por faixas levou o erro por caractere do Indra de 4,39% para 1,79% e, com a ordem da API e o dicionário, para 0,16%; e levou o do PP-OCRv5 de 1,96% para 0,14%, porque o `agrupar_em_linhas` deixou de embaralhar as linhas na parte curvada. Com a página aplanada, nem o modelo de linguagem, nem o classificador de escrita, nem o leitor de letra de mão mudaram o texto, e a configuração do Indra ficou com três modelos. O autor decidiu adotar o Indra, com o PP-OCRv5 de reserva.

Depois da decisão, o WarpDoc (seção 6.5) mostrou o limite do Indra em documentos muito deformados ou com a folha mal recortada: 57% das palavras recuperadas contra 76% do PP-OCRv5, e 65% contra 79% com a folha achada. O port para o APK (seção 7) ficou idêntico à API nas páginas de teste e de 2 a 4 vezes mais rápido que o PP-OCRv5 no emulador, com o APK 5,8 MB menor.

## 10. Limitações

O conjunto com gabarito de fotos reais tem só duas páginas, de um mesmo documento; as fotos pessoais não têm gabarito, e a referência delas (o PP-OCRv5) também erra. As páginas que imitam foto não reproduzem todas as dificuldades das fotos reais (fontes, impressão, papel). O texto da Wikipédia tem grafias fora do padrão brasileiro ("autónomos") e erros ("algarísmos"), que a correção de acentos leva para a forma brasileira e que contam como erro contra o gabarito. A lista de palavras tem faltas ("itens") e formas antigas, e a correção tira o acento de uma palavra impressa com acento fora do padrão ("Itaipú" vira "Itaipu"). O aplanamento corrige só a inclinação que varia com a altura (a curvatura da folha de cima para baixo), não dobras nem curvaturas nas laterais. O WarpDoc é em inglês, então mede a geometria e a leitura em geral, mas não os acentos; nele, a detecção de cantos é automática, sem o ajuste manual que o app oferece quando a folha não é achada, e a referência é a leitura da versão digital por um dos motores, não um gabarito. Os tempos do APK são de um emulador no mesmo notebook, com variação grande entre rodadas, e faltam as medidas num celular de verdade.

## 11. Conclusões

Sozinho, o Indra não substituiria o PP-OCRv5 no MiniScan: perde acentos e linhas nas fotos de folhas curvadas, e o próprio modelo de ordem embaralha parágrafos. Com três ajustes sem treino em volta dele (aplanar a página por faixas, ordenar as linhas com a regra da API e corrigir os acentos por dicionário, com cautela), ele fica perto do PP-OCRv5 nas páginas e fotos de documentos em português das seções 6.1 a 6.4, lendo cerca de 15 vezes mais rápido na API e de 2 a 4 vezes mais rápido no APK. Dos três ajustes, aplanar a página é o que mais pesa nas fotos reais, e serve aos dois motores: com ele, o próprio PP-OCRv5 deixou de embaralhar as linhas da folha curvada. O limite está nos documentos muito deformados e nas fotos em que a folha não é achada (seção 6.5): ali o Indra, com caixas retas e a página reduzida a 1.024 px para achar as linhas, recupera bem menos texto que o PP-OCRv5, que fica de reserva na API.
