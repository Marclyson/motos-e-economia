"""Specs Deneb (Vega-Lite) do painel.

curva_paises é a spec modelo: dados no grão do gráfico (um país por linha, sem aggregate dentro da spec, para o
ponto manter a identidade e acionar a página de dica), escala log nos dois eixos como no teste H1, cor só para
o Brasil (amarelo Dome), opacidade que esmaece o que não está selecionado ou realçado, dica de reserva curta e
títulos em português. As specs das outras páginas ficam em specs_paginas.py.
"""

INK, CINZA, CINZA_CLARO, BORDA, AMARELO = "#191919", "#605E5C", "#A19F9D", "#E1DFDD", "#F2C811"
CINZA_PONTO = "#C8C6C4"

DENEB_CFG = {
    "locale": {"number": {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["R$ ", ""]},
               "time": {"dateTime": "%A, %e de %B de %Y. %X", "date": "%d/%m/%Y", "time": "%H:%M:%S",
                        "periods": ["AM", "PM"],
                        "days": ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"],
                        "shortDays": ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"],
                        "months": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                                   "setembro", "outubro", "novembro", "dezembro"],
                        "shortMonths": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov",
                                        "dez"]}},
    "autosize": {"type": "fit", "contains": "padding"}, "background": "transparent",
    "font": "Segoe UI, Open Sans, sans-serif", "view": {"stroke": None},
    "axis": {"labelColor": CINZA, "titleColor": CINZA, "labelFontSize": 10, "titleFontSize": 10,
             "titleFontWeight": "normal", "gridColor": "#EDEBE9", "domain": False, "tickColor": BORDA},
    # o padrão do Vega corta rótulos de legenda em 160 px e de eixo em 180 px, com reticências
    "legend": {"labelColor": CINZA, "titleColor": CINZA, "labelFontSize": 10, "symbolType": "circle",
               "labelLimit": 320},
    "bar": {"cornerRadiusEnd": 0}, "line": {"strokeWidth": 2}}


def esmaecer(*medidas_realce, base=1.0):
    """Opacidade: esmaece o que não está selecionado (clique neste visual) nem realçado (clique em outro)."""
    cond = [{"test": "datum.__selected__ == 'off'", "value": round(base * 0.2, 2)}]
    cond += [{"test": f"datum['{m}__highlightStatus'] == 'off'", "value": round(base * 0.2, 2)}
             for m in medidas_realce]
    return {"condition": cond, "value": base}


EIXO_PIB = {"type": "quantitative", "scale": {"type": "log", "nice": False, "padding": 12},
            "title": "PIB per capita PPC (US$ internacional de 2021, escala log)",
            "axis": {"values": [2000, 5000, 10000, 20000, 50000, 100000], "format": "~s", "labelFlush": False}}
EIXO_MOTOS = {"type": "quantitative", "scale": {"type": "log", "nice": False, "padding": 12},
              "title": "Motos por mil hab. (log)",
              "axis": {"values": [1, 2, 5, 10, 20, 50, 100, 200, 500], "format": "~s"}}


def curva_paises():
    """Spec modelo. Um ponto por país: PIB PPC (x, log) contra motos por mil (y, log) no recorte escolhido, a reta
    do H1 (ajustada na média de 2015 a 2019) e o nome dos 15 destacados.
    Campos: País, Destaque, [Motos por mil (país)], [PIB PPC (país)], [Estimativa do H1], [Intercepto do H1]."""
    x = {**EIXO_PIB, "field": "PIB PPC (país)"}
    y = {**EIXO_MOTOS, "field": "Motos por mil (país)"}
    dica = [{"field": "País"},
            {"field": "Motos por mil (país)", "type": "quantitative", "title": "Motos por mil hab.", "format": ",.1f"},
            {"field": "PIB PPC (país)", "type": "quantitative", "title": "PIB per capita PPC (US$)", "format": ",.0f"}]
    return {
        "data": {"name": "dataset"},
        "transform": [
            {"filter": "isValid(datum['PIB PPC (país)']) && isValid(datum['Motos por mil (país)']) && "
                       "datum['PIB PPC (país)'] > 0 && datum['Motos por mil (país)'] > 0"},
            {"calculate": "datum['País'] == 'Brasil' ? 'Brasil' : datum['Destaque']", "as": "papel"},
            # reta do H1: ln(motos) = a + b ln(PIB), desenhada nos próprios pontos (é reta em escala log)
            {"calculate": "exp(datum['Intercepto do H1'] + datum['Estimativa do H1'] * log(datum['PIB PPC (país)']))",
             "as": "prevista"}],
        "layer": [
            {"mark": {"type": "line", "color": INK, "strokeWidth": 1.5, "strokeDash": [6, 4]},
             "encoding": {"x": x, "y": {**y, "field": "prevista"}, "order": {"field": "PIB PPC (país)"}}},
            {"mark": {"type": "circle", "stroke": "#FFFFFF", "strokeWidth": 1, "cursor": "pointer"},
             "encoding": {
                 "x": x, "y": y,
                 "color": {"field": "papel", "type": "nominal",
                           "scale": {"domain": ["Brasil", "Destacado", "Outros países"],
                                     "range": [AMARELO, INK, CINZA_PONTO]},
                           "legend": {"orient": "bottom", "direction": "horizontal", "title": None}},
                 "size": {"condition": {"test": "datum.papel == 'Brasil'", "value": 160}, "value": 70},
                 "opacity": esmaecer("Motos por mil (país)", base=0.95),
                 "tooltip": dica}},
            {"transform": [{"filter": "datum.papel != 'Outros países'"}],
             "mark": {"type": "text", "fontSize": 9, "align": "left", "dx": 7, "dy": -1, "color": INK},
             "encoding": {"x": x, "y": y, "text": {"field": "País"}, "opacity": esmaecer("Motos por mil (país)")}},
            {"data": {"values": [{}]},
             "mark": {"type": "text", "fontSize": 9, "color": CINZA, "align": "right", "baseline": "bottom"},
             "encoding": {"x": {"value": {"expr": "width - 4"}}, "y": {"value": {"expr": "height - 4"}},
                          "text": {"value": "Tracejado: reta do teste H1 (média de 2015 a 2019)"}}}]}


GRUPOS_TESTE = ["Principal", "Robustez", "Exploratório"]


def floresta_testes(hipotese: str):
    """Spec modelo das florestas. Um teste por linha (só os da hipótese), ponto na estimativa e traço no IC de
    95 %, linha do zero. b e rho dividem o eixo: o rótulo de cada linha diz qual é.
    Campos: Teste, ordem_teste, [Estimativa do teste], [IC inferior do teste], [IC superior do teste], [p do teste],
    [n do teste], [Estatística do teste], [Grupo do teste], [Hipótese do teste], [Resultado do teste]."""
    x = {"field": "Estimativa do teste", "type": "quantitative", "title": "Estimativa (b ou rho) e IC de 95 %",
         "scale": {"zero": True, "nice": True}}
    return {
        "data": {"name": "dataset"},
        "padding": {"left": 2, "top": 2, "right": 58, "bottom": 4},
        "transform": [
            {"filter": f"datum['Hipótese do teste'] == '{hipotese}'"},
            {"calculate": "datum['Teste'] + ' (' + datum['Estatística do teste'] + ')'", "as": "linha"}],
        "encoding": {
            "y": {"field": "linha", "type": "nominal", "sort": {"field": "ordem_teste", "order": "ascending"},
                  "title": None, "axis": {"labelLimit": 260, "ticks": False}},
            "tooltip": [
                {"field": "Teste"}, {"field": "Grupo do teste", "title": "Grupo"},
                {"field": "Estatística do teste", "title": "Estatística"},
                {"field": "Estimativa do teste", "type": "quantitative", "title": "Estimativa", "format": "+.3f"},
                {"field": "IC inferior do teste", "type": "quantitative", "title": "IC inferior", "format": "+.3f"},
                {"field": "IC superior do teste", "type": "quantitative", "title": "IC superior", "format": "+.3f"},
                {"field": "p do teste", "type": "quantitative", "title": "p", "format": ".3f"},
                {"field": "n do teste", "type": "quantitative", "title": "n", "format": ",.0f"},
                {"field": "Resultado do teste", "title": "Resultado"}]},
        "layer": [
            {"mark": {"type": "rule", "color": "#A19F9D", "strokeDash": [4, 3]},
             "encoding": {"y": None, "x": {"datum": 0, "type": "quantitative"}}},
            {"mark": {"type": "rule", "color": "#8A8886", "strokeWidth": 2},
             "encoding": {"x": {**x, "field": "IC inferior do teste"}, "x2": {"field": "IC superior do teste"}}},
            {"mark": {"type": "point", "filled": True, "shape": "square", "size": 70, "stroke": INK,
                      "strokeWidth": 1.5},
             "encoding": {"x": x,
                          "fill": {"condition": {"test": "datum['Grupo do teste'] == 'Principal'", "value": INK},
                                   "value": "#FFFFFF"}}},
            {"transform": [{"calculate": "datum['p do teste'] < 0.001 ? 'p < 0,001' : "
                                         "'p ' + format(datum['p do teste'], '.2f')", "as": "rot_p"}],
             "mark": {"type": "text", "fontSize": 10, "color": CINZA, "align": "left", "dx": 8},
             "encoding": {"x": {"value": {"expr": "width"}}, "text": {"field": "rot_p"}}}]}


MAX_ROTULOS = 8  # acima disso os nomes no fim das linhas se atropelam; fica a dica


def trajetorias():
    """Spec modelo das linhas. Motos por mil habitantes por ano, uma linha por país escolhido, com o nome no fim.
    Campos: País, Ano, [Motos por mil (ano)], [PIB PPC (ano)], [Carros por mil (ano)]."""
    x = {"field": "Ano", "type": "quantitative", "title": None,
         "axis": {"format": "d", "values": [1994, 2000, 2005, 2010, 2015, 2020, 2025], "grid": False},
         "scale": {"domain": [1994, 2027]}}
    y = {"field": "Motos por mil (ano)", "type": "quantitative", "title": "Motos por mil habitantes"}
    cor = {"field": "País", "type": "nominal", "legend": None,
           "scale": {"range": [INK, "#605E5C", "#A19F9D", "#3C3C41", "#8A8886", "#7A7574", "#C8C6C4", "#323130"]},
           "condition": {"test": "datum['País'] == 'Brasil'", "value": AMARELO}}
    return {
        "data": {"name": "dataset"},
        "transform": [{"filter": "isValid(datum['Motos por mil (ano)'])"}],
        "layer": [
            {"mark": {"type": "line", "strokeWidth": 2, "point": {"size": 14}},
             "encoding": {"x": x, "y": y, "color": cor, "detail": {"field": "País"},
                          "opacity": esmaecer("Motos por mil (ano)"),
                          "tooltip": [{"field": "País"}, {"field": "Ano", "type": "quantitative", "format": "d"},
                                      {"field": "Motos por mil (ano)", "type": "quantitative",
                                       "title": "Motos por mil hab.", "format": ",.1f"},
                                      {"field": "Carros por mil (ano)", "type": "quantitative",
                                       "title": "Carros por mil hab.", "format": ",.1f"},
                                      {"field": "PIB PPC (ano)", "type": "quantitative",
                                       "title": "PIB per capita PPC (US$)", "format": ",.0f"}]}},
            {"transform": [{"joinaggregate": [{"op": "distinct", "field": "País", "as": "n_paises"}]},
                           {"filter": f"datum.n_paises <= {MAX_ROTULOS}"},
                           {"joinaggregate": [{"op": "max", "field": "Ano", "as": "ultimo"}], "groupby": ["País"]},
                           {"filter": "datum['Ano'] == datum.ultimo"}],
             "mark": {"type": "text", "align": "left", "dx": 5, "fontSize": 10, "fontWeight": "bold"},
             "encoding": {"x": x, "y": y, "text": {"field": "País"}, "color": cor}}]}


def caminhos():
    """Os mesmos países no plano renda × motos: um caminho por país, ano a ano, com o nome e o último ano na
    ponta. Campos: País, Ano, [Motos por mil (ano)], [PIB PPC (ano)]."""
    x = {**EIXO_PIB, "field": "PIB PPC (ano)"}
    y = {**EIXO_MOTOS, "field": "Motos por mil (ano)"}
    cor = trajetorias()["layer"][0]["encoding"]["color"]
    base = [{"filter": "isValid(datum['Motos por mil (ano)']) && isValid(datum['PIB PPC (ano)']) && "
                       "datum['Motos por mil (ano)'] > 0 && datum['PIB PPC (ano)'] > 0"},
            {"joinaggregate": [{"op": "min", "field": "Ano", "as": "primeiro"},
                               {"op": "max", "field": "Ano", "as": "ultimo"}], "groupby": ["País"]}]
    return {
        "data": {"name": "dataset"},
        "transform": base,
        "layer": [
            {"mark": {"type": "line", "strokeWidth": 1.8, "point": {"size": 10}},
             "encoding": {"x": x, "y": y, "color": cor, "detail": {"field": "País"}, "order": {"field": "Ano"},
                          "opacity": esmaecer("Motos por mil (ano)"),
                          "tooltip": [{"field": "País"}, {"field": "Ano", "type": "quantitative", "format": "d"},
                                      {"field": "Motos por mil (ano)", "type": "quantitative",
                                       "title": "Motos por mil hab.", "format": ",.1f"},
                                      {"field": "PIB PPC (ano)", "type": "quantitative",
                                       "title": "PIB per capita PPC (US$)", "format": ",.0f"}]}},
            {"transform": [{"joinaggregate": [{"op": "distinct", "field": "País", "as": "n_paises"}]},
                           {"filter": f"datum.n_paises <= {MAX_ROTULOS} && datum['Ano'] == datum.ultimo"},
                           {"calculate": "datum['País'] + ' ' + datum['Ano']", "as": "rotulo"}],
             "mark": {"type": "text", "align": "left", "dx": 5, "fontSize": 9},
             "encoding": {"x": x, "y": y, "text": {"field": "rotulo"}, "color": cor}}]}
