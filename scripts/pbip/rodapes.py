"""Rodapé "Como ler este gráfico" dentro do cartão de cada gráfico: como ler e interpretar, com exemplos que seguem
o filtro.

Mesma regra do tour e das conclusões: todo número que vem dos dados entra como {Medida:formato} e vira FORMAT no
contexto atual. O cartão é uma moldura (cartao_<gráfico>) com o gráfico em cima, sem borda própria, e o rodapé
(rodape_<gráfico>) embaixo, separado por um fio.
"""

import math

from modelo import medida
from tour_medidas import MARCA, texto_dax

ROTULO = "Como ler este gráfico."
MARGEM = 12  # recuo do rodapé dentro do cartão, nos lados e embaixo
LINHA, FONTE = 15, 11  # px
PASTA = "Rodapés"

CSS_RODAPE = """*{font-family:'Segoe UI','Open Sans',sans-serif;box-sizing:border-box}
html,body{margin:0;overflow:hidden;background:transparent}
.rd{font-size:11px;line-height:15px;color:#605E5C;border-top:1px solid #EDEBE9;padding-top:6px}
.rd .c{font-weight:700;color:#967100}
.rd b{color:#191919;font-weight:700}"""

TEXTOS = {
    "curva": (
        "Cada ponto é um país, nos dois eixos em escala log. O tracejado é a reta do teste H1: se a renda ordenasse "
        "os países, os pontos se juntariam em volta de uma reta que desce. Neste recorte, a inclinação é "
        "{Inclinação no recorte:s2} com {Países na curva:0} países. Clique num país para ver os números no placar."),
    "floresta_h1": (
        "Quadrado preto: o teste principal; branco: robustez e exploratório. A linha é o intervalo de 95 %: se ele "
        "cruza o zero, os dados não descartam ausência de relação. Fixos, não mudam com filtros."),
    "trajetorias": (
        "Uma linha por país escolhido na gaveta de filtros. Linha que desce: o país perdeu motos por habitante. "
        "{Países que perderam motos:0} dos {Países com trajetória:0} países terminaram abaixo do primeiro ano."),
    "caminhos": (
        "O mesmo país ao longo dos anos, agora com a renda no eixo horizontal: o caminho vai da esquerda para a "
        "direita quando o país enriquece. Caminho que sobe é país que enriqueceu e ganhou motos."),
    "razao": (
        "Círculos são países; quadrados, UFs, com a renda convertida em PPC. Acima da linha do 1 há mais motos que "
        "carros: {Países com mais motos que carros:0} países e {UFs com mais motos que carros:0} UFs neste recorte."),
    "mapa": (
        "Cada ponto é o centro de um município, mais escuro onde a moto pesa mais na frota. A mediana do filtro é "
        "{Participação mediana dos municípios:%1}. Passe o mouse para ver o município."),
    "dispersao_municipios": (
        "Cada ponto é um município; a linha preta é a tendência. Se ela desce, a moto pesa menos onde o PIB per "
        "capita é maior. Spearman no filtro: {Correlação de postos no filtro:s2}. O PIB municipal vai até 2023."),
    "frota_municipio": (
        "Motos e automóveis registrados em {Município em foco}, mês a mês. Hoje são "
        "{Motos por automóvel no município no último mês:2} motos por automóvel."),
    "indices": (
        "Todas as linhas começam em 100 em jan/2013, para comparar o ritmo. Linha contínua: motos; tracejada: "
        "automóveis. Amarelo é o município; preto, a UF; cinza, o Brasil."),
}


def nome_medida(grafico: str) -> str:
    return f"_rodapé {grafico}"


def _estimativa(texto: str) -> str:
    """Número formatado vira oito caracteres; texto de medida (como a força do r) vira doze."""
    return MARCA.sub(lambda m: "0" * (8 if m.group(2) else 12), texto)


def altura(grafico: str, largura: float) -> int:
    """Altura do rodapé (fio, texto e margem de baixo) para a largura do cartão. Estimativa com folga de uma
    linha a cada quatro; o validador de layout confere renderizando com os números de cada filtro."""
    por_linha = max(10, int((largura - 2 * MARGEM) / (FONTE * 0.52)))  # Segoe UI 11 px: ~5,7 px por caractere
    palavras = (ROTULO + " " + _estimativa(TEXTOS[grafico])).split()
    linhas, atual = 1, 0
    for p in palavras:
        if atual and atual + 1 + len(p) > por_linha:
            linhas, atual = linhas + 1, len(p)
        else:
            atual += (1 if atual else 0) + len(p)
    linhas += math.ceil(linhas / 4) - 1 if linhas > 3 else 0
    return 7 + linhas * LINHA + 6 + MARGEM  # 6 px de folga embaixo


def medidas_rodapes() -> list[str]:
    return [medida(nome_medida(g), f"\"<div class='rd'><span class='c'>{ROTULO} </span>\"\n    & "
                   + texto_dax(t) + "\n    & \"</div>\"", None, PASTA, f"Rodapé de leitura do gráfico {g}", True)
            for g, t in TEXTOS.items()]
