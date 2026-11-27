"""Gera as páginas de teste com gabarito (o texto verdadeiro ao lado de cada imagem).

Quatro conjuntos, gravados em <saída>/conjuntos/<conjunto>/:

- sinteticas (8): parágrafos de documento em português escritos para o teste (atas,
  editais, valores, datas, nomes acentuados), em 8 combinações de fonte, corpo (7 a 12 pt),
  resolução (200 ou 300 dpi) e inclinação (até 0,7°), com luz desigual, desfoque, ruído e
  JPEG 88;
- tabelas (4): duas tabelas (notas de alunos e orçamento), com grade e só com colunas
  alinhadas, com a mesma degradação; o gabarito .json traz as células linha a linha;
- fotos_simuladas (12): texto dos artigos da Wikipédia em avaliacao/dados/wikipedia
  (título em maiúsculas e parágrafos, 12 combinações de fonte e corpo de 8 a 11 pt), a
  300 dpi, "fotografado": a folha em perspectiva sobre a mesa num quadro de 12 MP (às vezes
  reduzido), com luz desigual, sombra, desfoque, ruído, reforço de nitidez e JPEG, e depois
  endireitada pelos cantos conhecidos, com o lado maior até 3000 px, como faz a API;
- fotos_dificeis (12): o mesmo, com a folha mais longe (letra de 18 a 25 px), mais
  desfoque, ruído alisado como o do celular, reforço de nitidez e JPEG mais fortes.

As fontes são as do Windows (Arial, Times New Roman, Calibri, Verdana, Georgia, Courier New,
Tahoma, Segoe UI, Cambria e Trebuchet). As sementes são fixas: o mesmo comando gera as mesmas
páginas.

Uso (na pasta backend): uv run python ../avaliacao/gerar_paginas.py [--saida PASTA]
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import AVALIACAO, SAIDA_PADRAO, gravar_texto, ler_texto  # noqa: E402

FONTES = Path(r"C:\Windows\Fonts")
LARGURA, ALTURA = int(8.27 * 300), int(11.69 * 300)  # A4 a 300 dpi (sintéticas e tabelas)
# As páginas que imitam foto usam a folha arredondada para 2480 x 3508 px.
LARGURA_FOTO, ALTURA_FOTO = 2480, 3508

# ---------- páginas sintéticas ----------
PARAGRAFOS = [
    "Ata da reunião ordinária da Comissão de Avaliação, realizada às 14h30 do dia 3 de março de 2026, na sala de reuniões da coordenação do curso.",
    "Estiveram presentes a coordenadora, o vice-coordenador e três docentes convidados; a secretária não compareceu por motivo de saúde e enviou justificativa.",
    "Após a leitura da pauta, discutiu-se a distribuição das bolsas de iniciação científica, cujo edital prevê seleção em duas etapas: análise do currículo e entrevista.",
    "O orçamento disponível é de R$ 48.750,00, dividido em quinze cotas mensais de R$ 3.250,00, conforme a Resolução nº 12/2025 e o § 3º do art. 5º do regimento.",
    "Ficou decidido que os relatórios parciais serão entregues até 30/06/2026 e os finais até 15/12/2026, sob pena de suspensão do pagamento da 2ª parcela.",
    "Questões sobre acessibilidade, atenção à saúde mental e conciliação entre estudo e trabalho também foram levantadas pelos representantes discentes.",
    "INFORMAÇÕES IMPORTANTES: A AUSÊNCIA NÃO JUSTIFICADA IMPLICARÁ A PERDA DA VAGA. ATENÇÃO AOS PRAZOS DE INSCRIÇÃO E À DOCUMENTAÇÃO EXIGIDA.",
    "Endereço para correspondência: Av. São João, 1.024, apto. 73, bairro Jardim Botânico, CEP 80210-150, Curitiba - PR. Telefone (41) 3333-0000.",
    "Os candidatos deverão apresentar cópia do histórico escolar, comprovante de matrícula e declaração de disponibilidade de vinte horas semanais.",
    "A divulgação do resultado preliminar ocorrerá no dia 22 de abril, e o prazo para recurso será de dois dias úteis, contados a partir da publicação.",
    "Não havendo mais nada a tratar, a reunião foi encerrada às 16h05, e eu, Joana Conceição Araújo, secretária ad hoc, lavrei a presente ata.",
    "Exceções à regra geral dependerão de análise prévia da comissão, que poderá solicitar informações complementares por e-mail ou por ofício.",
    "Itens de consumo: 12 resmas de papel A4, 3 cartuchos de tinta, 1 grampeador e 2 caixas de clipes; valor estimado de R$ 1.236,90 (mil duzentos e trinta e seis reais).",
    "Período de vigência: de 1º de agosto de 2026 a 31 de julho de 2027, podendo ser prorrogado uma única vez, por igual período, mediante aditivo.",
]  # fmt: skip
SINTETICAS = [  # (fonte, corpo em pt, dpi, inclinação em graus)
    ("arial", 11, 300, 0.0), ("times", 9, 300, 0.5), ("calibri", 8, 300, 0.0),
    ("verdana", 7, 300, 0.0), ("georgia", 10, 200, 0.0), ("cour", 9, 300, -0.4),
    ("arial", 7, 200, 0.0), ("times", 12, 200, -0.7),
]  # fmt: skip


def quebrar(texto: str, fonte, largura: float) -> list[str]:
    linhas, atual = [], ""
    for palavra in texto.split():
        teste = f"{atual} {palavra}".strip()
        if fonte.getlength(teste) <= largura:
            atual = teste
        else:
            if atual:
                linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def degradar_como_impressa(img: Image.Image, inclinacao: float, dpi: int, rng) -> np.ndarray:
    """Luz desigual, inclinação, desfoque, ruído, resolução e JPEG 88 (páginas sintéticas)."""
    a = np.asarray(img).astype(np.float32)
    yy, xx = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
    luz = 0.80 + 0.20 * np.cos((xx / LARGURA - 0.3) * np.pi * 0.8) * np.cos(
        (yy / ALTURA - 0.2) * np.pi * 0.6
    )
    a = a * luz[..., None] * np.array([1.0, 0.98, 0.95], dtype=np.float32)
    if inclinacao:
        giro = cv2.getRotationMatrix2D((LARGURA / 2, ALTURA / 2), inclinacao, 1.0)
        a = cv2.warpAffine(a, giro, (LARGURA, ALTURA), borderValue=(235, 235, 230))
    a = cv2.GaussianBlur(a, (0, 0), 1.0)
    a += rng.normal(0, 4, a.shape).astype(np.float32)
    a = np.clip(a, 0, 255).astype(np.uint8)
    if dpi != 300:
        f = dpi / 300
        a = cv2.resize(a, (int(LARGURA * f), int(ALTURA * f)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(
        ".jpg", cv2.cvtColor(a, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88]
    )
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def pagina_sintetica(fonte_nome: str, pt: int, dpi: int, inclinacao: float, semente: int):
    rng = np.random.default_rng(semente)
    margem = 240
    img = Image.new("RGB", (LARGURA, ALTURA), (255, 255, 255))
    desenho = ImageDraw.Draw(img)
    px = round(pt * 300 / 72)
    fonte = ImageFont.truetype(str(FONTES / f"{fonte_nome}.ttf"), px)
    verdade, y = [], margem
    for i in list(rng.permutation(len(PARAGRAFOS))) * 3:
        linhas = quebrar(PARAGRAFOS[i], fonte, LARGURA - 2 * margem)
        if y + len(linhas) * px * 1.45 > ALTURA - margem:
            break
        for linha in linhas:
            desenho.text((margem, y), linha, font=fonte, fill=(25, 25, 25))
            verdade.append(linha)
            y += int(px * 1.45)
        y += int(px * 0.8)
    return degradar_como_impressa(img, inclinacao, dpi, rng), "\n".join(verdade)


# ---------- páginas com tabela ----------
NOTAS = [
    ["Aluno", "Nota 1", "Nota 2", "Média", "Situação"],
    ["Ana Beatriz Simões", "8,5", "9,0", "8,75", "Aprovada"],
    ["Bruno Conceição", "6,0", "5,5", "5,75", "Recuperação"],
    ["Cecília Araújo", "9,5", "10,0", "9,75", "Aprovada"],
    ["Davi Gonçalves", "4,0", "6,5", "5,25", "Recuperação"],
    ["Élida Magalhães", "7,0", "7,5", "7,25", "Aprovada"],
    ["Fábio Lourenço", "3,5", "4,0", "3,75", "Reprovado"],
    ["Gisele Antônia", "8,0", "8,5", "8,25", "Aprovada"],
    ["Hélio Marçal", "5,0", "7,0", "6,00", "Aprovado"],
]
ORCAMENTO = [
    ["Item", "Qtd.", "Valor unitário", "Total"],
    ["Resma de papel A4", "12", "R$ 32,90", "R$ 394,80"],
    ["Cartucho de tinta preta", "3", "R$ 89,50", "R$ 268,50"],
    ["Grampeador de mesa", "1", "R$ 45,00", "R$ 45,00"],
    ["Caixa de clipes nº 2", "2", "R$ 7,80", "R$ 15,60"],
    ["Pasta suspensa", "25", "R$ 3,40", "R$ 85,00"],
    ["Marcador de texto", "10", "R$ 4,25", "R$ 42,50"],
    ["Envelope pardo", "50", "R$ 0,90", "R$ 45,00"],
    ["Total geral", "", "", "R$ 896,40"],
]
TABELAS = [  # (células, fonte, corpo em pt, com grade, dpi, inclinação)
    (NOTAS, "arial", 10, True, 300, 0.0), (ORCAMENTO, "calibri", 10, False, 300, 0.3),
    (NOTAS, "times", 9, True, 200, -0.4), (ORCAMENTO, "verdana", 8, False, 200, 0.0),
]  # fmt: skip
NEGRITO = {"arial": "arialbd", "times": "timesbd", "calibri": "calibrib", "verdana": "verdanab"}


def pagina_com_tabela(celulas, fonte_nome, pt, grade, dpi, inclinacao, semente):
    rng = np.random.default_rng(semente)
    margem = 240
    img = Image.new("RGB", (LARGURA, ALTURA), (255, 255, 255))
    d = ImageDraw.Draw(img)
    px = round(pt * 300 / 72)
    fonte = ImageFont.truetype(str(FONTES / f"{fonte_nome}.ttf"), px)
    negrito = ImageFont.truetype(str(FONTES / f"{NEGRITO[fonte_nome]}.ttf"), px)
    titulo = ImageFont.truetype(str(FONTES / f"{NEGRITO[fonte_nome]}.ttf"), round(px * 1.4))
    verdade = ["Relatório da coordenação"]
    y = margem
    d.text((margem, y), verdade[0], font=titulo, fill=(20, 20, 20))
    y += int(px * 2.6)
    for linha in quebrar(PARAGRAFOS[1], fonte, LARGURA - 2 * margem):
        d.text((margem, y), linha, font=fonte, fill=(25, 25, 25))
        verdade.append(linha)
        y += int(px * 1.45)
    y += int(px * 1.2)
    colunas = len(celulas[0])
    larguras = [
        max(negrito.getlength(linha[c]) for linha in celulas) + px * 1.6 for c in range(colunas)
    ]
    sobra = (LARGURA - 2 * margem - sum(larguras)) / colunas
    larguras = [w + max(0, sobra) for w in larguras]
    altura_linha = int(px * 2.0)
    topo = y
    for i, linha in enumerate(celulas):
        x = margem
        for c, texto in enumerate(linha):
            f = negrito if i == 0 or (not grade and i == len(celulas) - 1) else fonte
            tx = x + larguras[c] - px * 0.6 - f.getlength(texto) if c > 0 else x + px * 0.6
            d.text((tx, y + px * 0.45), texto, font=f, fill=(25, 25, 25))
            x += larguras[c]
        verdade.append(" ".join(c for c in linha if c))
        y += altura_linha
        if not grade and i in (0, len(celulas) - 2):
            d.line([(margem, y - 4), (margem + sum(larguras), y - 4)], fill=(60, 60, 60), width=3)
    if grade:
        for i in range(len(celulas) + 1):
            yl = topo + i * altura_linha
            d.line([(margem, yl), (margem + sum(larguras), yl)], fill=(60, 60, 60), width=3)
        x = margem
        for c in range(colunas + 1):
            d.line([(x, topo), (x, topo + len(celulas) * altura_linha)], fill=(60, 60, 60), width=3)
            if c < colunas:
                x += larguras[c]
    y += int(px * 1.5)
    for linha in quebrar(PARAGRAFOS[4], fonte, LARGURA - 2 * margem):
        d.text((margem, y), linha, font=fonte, fill=(25, 25, 25))
        verdade.append(linha)
        y += int(px * 1.45)
    return degradar_como_impressa(img, inclinacao, dpi, rng), "\n".join(verdade)


# ---------- páginas que imitam a foto do celular ----------
FOTOS = [  # (fonte, corpo em pt)
    ("arial.ttf", 10), ("times.ttf", 11), ("calibri.ttf", 11), ("verdana.ttf", 9),
    ("georgia.ttf", 10), ("tahoma.ttf", 9), ("segoeui.ttf", 10), ("cambria.ttc", 11),
    ("arial.ttf", 8), ("times.ttf", 9), ("trebuc.ttf", 10), ("calibri.ttf", 9),
]  # fmt: skip
PERMITIDAS = set(
    " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]_abcdefghijklmnopqrstuvwxyz"
    "áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇºª°§–—“”‘’«»…"
)
MARGEM_FOTO = 220


def paragrafos_de(arquivo: Path) -> list[str]:
    espacos = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2009": " "})
    paragrafos = [" ".join(p.translate(espacos).split()) for p in ler_texto(arquivo).splitlines()]
    return [p for p in paragrafos if len(p) > 80 and set(p) <= PERMITIDAS]


def compor_pagina_de_artigo(artigos: list[Path], k: int, fonte_nome: str, pt: int, rng):
    arquivo = artigos[k % len(artigos)]
    i = artigos.index(arquivo)
    paragrafos = []
    for j in range(len(artigos)):  # o artigo da página e, se ele for curto, os seguintes
        paragrafos += paragrafos_de(artigos[(i + j) % len(artigos)])
        if sum(map(len, paragrafos)) > 9000:
            break
    img = Image.new("L", (LARGURA_FOTO, ALTURA_FOTO), 255)
    desenho = ImageDraw.Draw(img)
    px = round(pt * 300 / 72)
    fonte = ImageFont.truetype(str(FONTES / fonte_nome), px)
    titulo = ImageFont.truetype(str(FONTES / fonte_nome), round(px * 1.5))
    nome = arquivo.stem.replace("_", " ").upper()
    verdade, y = [nome], MARGEM_FOTO
    desenho.text((MARGEM_FOTO, y), nome, font=titulo, fill=20)
    y += int(px * 1.5 * 1.8)
    inicio = int(rng.integers(0, max(1, min(len(paragrafos_de(arquivo)), len(paragrafos) - 8))))
    cheia = False
    for p in paragrafos[inicio:] + paragrafos[:inicio]:
        for linha in quebrar(p, fonte, LARGURA_FOTO - 2 * MARGEM_FOTO):
            if y + px * 1.4 > ALTURA_FOTO - MARGEM_FOTO:
                cheia = True
                break
            desenho.text((MARGEM_FOTO, y), linha, font=fonte, fill=int(rng.integers(15, 45)))
            verdade.append(linha)
            y += int(px * 1.4)
        if cheia:
            break
        y += int(px * 0.7)
    return np.asarray(img), "\n".join(verdade)


def fotografar(pagina: np.ndarray, rng, dificil: bool) -> np.ndarray:
    H, W = 4032, 3024
    ph, pw = pagina.shape
    escala = (rng.uniform(0.55, 0.7) if dificil else rng.uniform(0.78, 0.9)) * H / ph
    largura, altura = pw * escala, ph * escala
    cx, cy = W / 2 + rng.uniform(-0.03, 0.03) * W, H / 2 + rng.uniform(-0.02, 0.02) * H
    destino = np.array([[cx - largura / 2, cy - altura / 2], [cx + largura / 2, cy - altura / 2],
                        [cx + largura / 2, cy + altura / 2], [cx - largura / 2, cy + altura / 2]],
                       np.float32)  # fmt: skip
    trapezio = rng.uniform(0.0, 0.07) * largura  # celular inclinado: a borda de cima encolhe
    destino[0, 0] += trapezio
    destino[1, 0] -= trapezio
    destino += rng.normal(0, 0.01 * largura, destino.shape).astype(np.float32)
    origem = np.array([[0, 0], [pw, 0], [pw, ph], [0, ph]], np.float32)
    m = cv2.getPerspectiveTransform(origem, destino)
    papel = np.stack([pagina.astype(np.float32)] * 3, -1) * np.array([0.97, 0.98, 1.0], np.float32)
    folha = cv2.warpPerspective(papel, m, (W, H), flags=cv2.INTER_AREA)
    mascara = cv2.warpPerspective(np.ones((ph, pw), np.float32), m, (W, H), flags=cv2.INTER_LINEAR)
    mascara = mascara[..., None]
    mesa = np.array(
        rng.choice([[70, 100, 140], [120, 120, 125], [60, 75, 95], [150, 160, 170]]), np.float32
    )
    fundo = mesa + rng.normal(0, 8, (H, W, 3)).astype(np.float32)
    quadro = folha * mascara + fundo * (1 - mascara)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    luz = 0.72 + 0.28 * np.cos((xx / W - rng.uniform(0, 1)) * np.pi * 0.9) * np.cos(
        (yy / H - rng.uniform(0, 1)) * np.pi * 0.7
    )
    sx, sy, sr = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0.25, 0.45) * W
    sombra = 1 - rng.uniform(0.15, 0.3) * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * sr**2))
    quadro *= (luz * sombra)[..., None] * np.array([0.92, 0.97, 1.0], np.float32)
    quadro = cv2.GaussianBlur(
        quadro, (0, 0), rng.uniform(1.3, 2.1) if dificil else rng.uniform(0.9, 1.7)
    )
    ruido = rng.uniform(4.0, 8.0) if dificil else rng.uniform(2.0, 5.0)
    quadro += rng.normal(0, ruido, quadro.shape).astype(np.float32)
    if dificil:  # o celular alisa o ruído do papel
        quadro = cv2.bilateralFilter(np.clip(quadro, 0, 255).astype(np.float32), 7, 30, 5)
    borrada = cv2.GaussianBlur(quadro, (0, 0), 2.0)
    reforco = rng.uniform(0.9, 1.5) if dificil else rng.uniform(0.3, 0.8)
    quadro = quadro + reforco * (quadro - borrada)  # reforço de nitidez do celular
    reducao = (
        rng.uniform(0.6, 0.8)
        if dificil
        else (1.0 if rng.uniform() < 0.5 else rng.uniform(0.7, 0.85))
    )
    if reducao < 1:
        quadro = cv2.resize(quadro, None, fx=reducao, fy=reducao, interpolation=cv2.INTER_AREA)
        destino *= reducao
    quadro = np.clip(quadro, 0, 255).astype(np.uint8)
    qualidade = int(rng.integers(68, 82) if dificil else rng.integers(82, 93))
    ok, buf = cv2.imencode(".jpg", quadro, [cv2.IMWRITE_JPEG_QUALITY, qualidade])
    foto = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    # Endireita pelos cantos conhecidos, com o lado maior até 3000 px (a API faz o mesmo).
    lado_x = max(np.linalg.norm(destino[1] - destino[0]), np.linalg.norm(destino[2] - destino[3]))
    lado_y = max(np.linalg.norm(destino[3] - destino[0]), np.linalg.norm(destino[2] - destino[1]))
    f = min(1.0, 3000 / max(lado_x, lado_y))
    saida_w, saida_h = int(lado_x * f), int(lado_y * f)
    alvo = np.array([[0, 0], [saida_w, 0], [saida_w, saida_h], [0, saida_h]], np.float32)
    homografia = cv2.getPerspectiveTransform(destino, alvo)
    return cv2.warpPerspective(foto, homografia, (saida_w, saida_h), flags=cv2.INTER_CUBIC)


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    argumentos.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    pasta = argumentos.parse_args().saida / "conjuntos"

    for k, (fonte, pt, dpi, incl) in enumerate(SINTETICAS):
        img, verdade = pagina_sintetica(fonte, pt, dpi, incl, 100 + k)
        (pasta / "sinteticas").mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(pasta / "sinteticas" / f"{k:02d}.png"), img)
        gravar_texto(pasta / "sinteticas" / f"{k:02d}.txt", verdade)
    print("sinteticas: 8 páginas", flush=True)

    for k, (celulas, fonte, pt, grade, dpi, incl) in enumerate(TABELAS):
        img, verdade = pagina_com_tabela(celulas, fonte, pt, grade, dpi, incl, 300 + k)
        (pasta / "tabelas").mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(pasta / "tabelas" / f"{k:02d}.png"), img)
        gravar_texto(pasta / "tabelas" / f"{k:02d}.txt", verdade)
        gravar_texto(pasta / "tabelas" / f"{k:02d}.json", json.dumps(celulas, ensure_ascii=False))
    print("tabelas: 4 páginas", flush=True)

    artigos = [
        a
        for a in sorted((AVALIACAO / "dados" / "wikipedia").glob("*.txt"))
        if a.stat().st_size > 500
    ]
    for conjunto, dificil, semente in (
        ("fotos_simuladas", False, 500),
        ("fotos_dificeis", True, 900),
    ):
        (pasta / conjunto).mkdir(parents=True, exist_ok=True)
        for k, (fonte, pt) in enumerate(FOTOS):
            rng = np.random.default_rng(semente + k)
            pagina, verdade = compor_pagina_de_artigo(artigos, k, fonte, pt, rng)
            cv2.imwrite(str(pasta / conjunto / f"{k:02d}.png"), fotografar(pagina, rng, dificil))
            gravar_texto(pasta / conjunto / f"{k:02d}.txt", verdade)
        print(f"{conjunto}: 12 páginas", flush=True)


if __name__ == "__main__":
    main()
