"""Specs Deneb (Vega-Lite) das paginas 3, 4 e 5 do painel motos-e-economia.

Segue o padrao de specs.py: data fixo em "dataset", sem aggregate (cada linha do
dataset e um ponto/linha com identidade), cores da marca Dome, titulos em portugues
e opacidade que esmaece o nao selecionado na camada principal.
"""

from specs import (
    AMARELO,
    BORDA,
    CINZA,
    CINZA_CLARO,
    CINZA_PONTO,
    EIXO_PIB,
    INK,
    esmaecer,
)

# domínio fixo: com poucos lugares no filtro o eixo log não encolhe a ponto de jogar texto para fora
RAZAO_Y = {"type": "quantitative", "scale": {"type": "log", "domain": [0.002, 10], "clamp": True, "nice": False},
           "title": "Motos por carro (log)"}


def razao_lugares():
    """Pagina Moto ou carro. Dispersao: PIB PPC (lugar) x razao moto/carro (y, log).

    Campos: Lugar, chave, tipo, destaque, Raz\u00e3o moto/carro, PIB PPC (lugar),
    Motos por mil (lugar), Carros por mil (lugar)."""
    x = {**EIXO_PIB, "field": "PIB PPC (lugar)"}
    y = {**RAZAO_Y, "field": "Raz\u00e3o moto/carro"}
    papel = {"calculate": "datum['chave'] == 'BRA' ? 'Brasil' : datum['destaque']", "as": "papel"}
    rotulo = {"calculate": "datum['tipo'] == 'UF' ? datum['chave'] : datum['Lugar']", "as": "rotulo"}
    filtro = ("isValid(datum['PIB PPC (lugar)']) && isValid(datum['Raz\u00e3o moto/carro']) && "
              "datum['PIB PPC (lugar)'] > 0 && datum['Raz\u00e3o moto/carro'] > 0")
    dica = [
        {"field": "Lugar"},
        {"field": "Raz\u00e3o moto/carro", "type": "quantitative", "title": "Raz\u00e3o moto/carro", "format": ",.2f"},
        {"field": "Motos por mil (lugar)", "type": "quantitative", "title": "Motos por mil hab.", "format": ",.1f"},
        {"field": "Carros por mil (lugar)", "type": "quantitative", "title": "Carros por mil hab.", "format": ",.1f"},
        {"field": "PIB PPC (lugar)", "type": "quantitative", "title": "PIB per capita PPC (US$)", "format": ",.0f"}]
    cor = {"field": "papel", "type": "nominal",
           "scale": {"domain": ["Brasil", "UF", "Destacado", "Outros pa\u00edses"],
                     "range": [AMARELO, "#967100", INK, CINZA_PONTO]},
           "legend": {"orient": "bottom", "direction": "horizontal", "title": None}}
    forma = {"field": "tipo", "type": "nominal",
             "scale": {"domain": ["Pa\u00eds", "UF"], "range": ["circle", "square"]},
             "legend": None}
    return {
        "data": {"name": "dataset"},
        "transform": [{"filter": filtro}, papel, rotulo],
        "layer": [
            {"mark": {"type": "rule", "color": BORDA, "strokeDash": [4, 3]},
             "encoding": {"y": {"datum": 1, "type": "quantitative"}}},
            {"data": {"values": [{}]},
             "mark": {"type": "text", "fontSize": 9, "color": CINZA, "align": "right", "baseline": "bottom"},
             "encoding": {"x": {"value": {"expr": "width - 4"}}, "y": {"datum": 1, "type": "quantitative"},
                          "text": {"value": "mais motos que carros acima desta linha"}}},
            {"mark": {"type": "point", "filled": True, "size": 42, "stroke": "#FFFFFF", "strokeWidth": 1, "cursor": "pointer"},
             "encoding": {"x": x, "y": y, "color": cor, "shape": forma,
                          "opacity": esmaecer("Raz\u00e3o moto/carro"), "tooltip": dica}},
            {"transform": [{"filter": "datum.papel != 'Outros pa\u00edses'"}],
             "mark": {"type": "text", "fontSize": 9, "align": "left", "dx": 7, "dy": -1, "color": INK},
             "encoding": {"x": x, "y": y, "text": {"field": "rotulo"},
                          "opacity": esmaecer("Raz\u00e3o moto/carro")}}]}


def mapa_municipios():
    """Brasil por municipio: circulos na latitude/longitude, cor = participacao das motos.

    Campos: Munic\u00edpio (UF), UF, Regi\u00e3o, latitude, longitude, Participa\u00e7\u00e3o das motos,
    PIB per capita municipal, Motos por mil hab. (munic\u00edpios), Popula\u00e7\u00e3o (munic\u00edpios)."""
    filtro = "isValid(datum['latitude']) && isValid(datum['Participa\u00e7\u00e3o das motos'])"
    cor = {"field": "Participa\u00e7\u00e3o das motos", "type": "quantitative",
           # faixas fixas: a legenda e as cores não mudam com o filtro, e o mapa compara regiões
           "scale": {"type": "threshold", "domain": [0.2, 0.35, 0.5, 0.65],
                     "range": ["#EDEBE9", "#D2D0CE", "#C8A400", "#967100", "#191919"]},
           "legend": {"orient": "bottom", "title": "Participa\u00e7\u00e3o das motos na frota", "format": ".0%"}}
    dica = [
        {"field": "Munic\u00edpio (UF)"},
        {"field": "Participa\u00e7\u00e3o das motos", "type": "quantitative",
         "title": "Participa\u00e7\u00e3o das motos", "format": ".1%"},
        {"field": "PIB per capita municipal", "type": "quantitative",
         "title": "PIB per capita municipal", "format": ",.0f"},
        {"field": "Motos por mil hab. (munic\u00edpios)", "type": "quantitative", "title": "Motos por mil hab.",
         "format": ",.1f"},
        {"field": "Popula\u00e7\u00e3o (munic\u00edpios)", "type": "quantitative", "title": "Popula\u00e7\u00e3o", "format": ",.0f"}]
    return {
        "data": {"name": "dataset"},
        # enquadramento fixo do Brasil: com filtro de UF ou município o mapa não dá zoom num ponto só
        "projection": {"type": "mercator", "center": [-54.4, -15.1],
                       "scale": {"expr": "min(width / 0.72, height / 0.76)"},
                       "translate": {"expr": "[width / 2, height / 2]"}},
        "transform": [{"filter": filtro}],
        "mark": {"type": "circle", "size": 9},
        "encoding": {
            "longitude": {"field": "longitude", "type": "quantitative"},
            "latitude": {"field": "latitude", "type": "quantitative"},
            "color": cor,
            "opacity": esmaecer("Participa\u00e7\u00e3o das motos"),
            "tooltip": dica}}


def dispersao_municipios():
    """Brasil por municipio: participacao das motos contra PIB per capita municipal (x, log).

    Campos: Munic\u00edpio (UF), UF, Regi\u00e3o, Participa\u00e7\u00e3o das motos, PIB per capita municipal,
    Motos por mil hab. (munic\u00edpios), Popula\u00e7\u00e3o (munic\u00edpios)."""
    x = {"field": "PIB per capita municipal", "type": "quantitative",
         "title": "PIB per capita municipal (R$ correntes, escala log)",
         "scale": {"type": "log", "nice": False, "padding": 12},
         "axis": {"values": [5000, 10000, 20000, 50000, 100000, 200000], "format": "~s"}}
    y = {"field": "Participa\u00e7\u00e3o das motos", "type": "quantitative",
         "title": "Participa\u00e7\u00e3o das motos na frota", "axis": {"format": ".0%"}}
    filtro = ("isValid(datum['PIB per capita municipal']) && isValid(datum['Participa\u00e7\u00e3o das motos']) && "
              "datum['PIB per capita municipal'] > 0")
    suave = {"loess": "Participa\u00e7\u00e3o das motos", "on": "PIB per capita municipal",
             "as": ["PIB per capita municipal_suave", "Participa\u00e7\u00e3o das motos_suave"]}
    x_suave = {**x, "field": "PIB per capita municipal_suave"}
    y_suave = {**y, "field": "Participa\u00e7\u00e3o das motos_suave"}
    return {
        "data": {"name": "dataset"},
        "transform": [{"filter": filtro}],
        "layer": [
            {"mark": {"type": "circle", "size": 10},
             "encoding": {"x": x, "y": y, "color": {"value": CINZA_CLARO},
                          "opacity": esmaecer("Participa\u00e7\u00e3o das motos", base=0.45)}},
            {"transform": [suave],
             "mark": {"type": "line", "color": INK, "strokeWidth": 2.5},
             "encoding": {"x": x_suave, "y": y_suave}},
            {"transform": [{"filter": "datum['Munic\u00edpio (UF)'] == 'Recife (PE)'"}],
             "mark": {"type": "circle", "color": AMARELO, "size": 90},
             "encoding": {"x": x, "y": y}},
            {"transform": [{"filter": "datum['Munic\u00edpio (UF)'] == 'Recife (PE)'"}],
             "mark": {"type": "text", "text": "Recife", "fontSize": 10, "color": INK, "align": "left", "dx": 5},
             "encoding": {"x": x, "y": y}}]}


def indices_frota():
    """Recife em foco: seis indices dobrados em linhas, cor pelo lugar, traco pelo veiculo.

    Campos: M\u00eas, \u00cdndice de motos no municipio, \u00cdndice de motos na UF, \u00cdndice de motos no Brasil,
    \u00cdndice de autom\u00f3veis no municipio, \u00cdndice de autom\u00f3veis na UF, \u00cdndice de autom\u00f3veis no Brasil,
    Municipio em foco."""
    indices = ["\u00cdndice de motos no munic\u00edpio", "\u00cdndice de motos na UF", "\u00cdndice de motos no Brasil",
               "\u00cdndice de autom\u00f3veis no munic\u00edpio", "\u00cdndice de autom\u00f3veis na UF",
               "\u00cdndice de autom\u00f3veis no Brasil"]
    dobra = {"fold": indices, "as": ["indice", "valor"]}
    veiculo = {"calculate": ("datum['indice'] == '\u00cdndice de motos no munic\u00edpio' || "
                             "datum['indice'] == '\u00cdndice de motos na UF' || "
                             "datum['indice'] == '\u00cdndice de motos no Brasil' ? 'Motos' : 'Autom\u00f3veis'"),
               "as": "veiculo"}
    lugar = {"calculate": ("datum['indice'] == '\u00cdndice de motos no munic\u00edpio' || "
                           "datum['indice'] == '\u00cdndice de autom\u00f3veis no munic\u00edpio' ? 'Munic\u00edpio' : "
                           "datum['indice'] == '\u00cdndice de motos na UF' || "
                           "datum['indice'] == '\u00cdndice de autom\u00f3veis na UF' ? 'UF' : 'Brasil'"),
             "as": "lugar"}
    x = {"field": "M\u00eas", "type": "temporal", "title": None, "axis": {"format": "%Y"}}
    y = {"field": "valor", "type": "quantitative", "title": "\u00cdndice (jan/2013 = 100)"}
    cor = {"field": "lugar", "type": "nominal",
           "scale": {"domain": ["Munic\u00edpio", "UF", "Brasil"],
                     "range": [AMARELO, INK, CINZA_CLARO]},
           "legend": {"orient": "bottom", "title": None}}
    traco = {"field": "veiculo", "type": "nominal",
             "scale": {"domain": ["Motos", "Autom\u00f3veis"], "range": [[1, 0], [5, 3]]},
             "legend": None}
    dica = [
        {"field": "M\u00eas", "type": "temporal", "title": "M\u00eas", "format": "%b/%Y"},
        {"field": "lugar", "title": "Lugar"},
        {"field": "veiculo", "title": "Ve\u00edculo"},
        {"field": "valor", "type": "quantitative", "title": "Valor", "format": ",.1f"}]
    return {
        "data": {"name": "dataset"},
        "transform": [dobra, veiculo, lugar],
        "layer": [
            {"mark": {"type": "rule", "color": BORDA, "strokeDash": [4, 3]},
             "encoding": {"y": {"datum": 100, "type": "quantitative"}}},
            {"mark": {"type": "line", "strokeWidth": 2},
             "encoding": {"x": x, "y": y, "color": cor, "strokeDash": traco,
                          "opacity": esmaecer(), "tooltip": dica}}]}


def frota_municipio():
    """Recife em foco: motos e automoveis dobrados em duas linhas, nome no ultimo mes.

    Campos: M\u00eas, Motos no municipio, Automoveis no municipio, Ciclomotores no municipio,
    Municipio em foco."""
    dobra = {"fold": ["Motos no munic\u00edpio", "Autom\u00f3veis no munic\u00edpio"], "as": ["veiculo", "valor"]}
    ultimo = {"joinaggregate": [{"op": "max", "field": "M\u00eas", "as": "ultimo"}], "groupby": ["veiculo"]}
    x = {"field": "M\u00eas", "type": "temporal", "title": None}
    y = {"field": "valor", "type": "quantitative", "title": "Ve\u00edculos na frota", "axis": {"format": "~s"}}
    cor = {"field": "veiculo", "type": "nominal",
           "scale": {"domain": ["Motos no munic\u00edpio", "Autom\u00f3veis no munic\u00edpio"],
                     "range": [AMARELO, INK]},
           "legend": None}
    dica = [
        {"field": "M\u00eas", "type": "temporal", "title": "M\u00eas", "format": "%d/%m/%Y"},
        {"field": "Motos no munic\u00edpio", "type": "quantitative", "title": "Motos no munic\u00edpio", "format": ",.0f"},
        {"field": "Autom\u00f3veis no munic\u00edpio", "type": "quantitative",
         "title": "Autom\u00f3veis no munic\u00edpio", "format": ",.0f"},
        {"field": "Ciclomotores no munic\u00edpio", "type": "quantitative",
         "title": "Ciclomotores no munic\u00edpio", "format": ",.0f"}]
    return {
        "data": {"name": "dataset"},
        "transform": [dobra],
        "layer": [
            {"mark": {"type": "line", "strokeWidth": 2},
             "encoding": {"x": x, "y": y, "color": cor, "opacity": esmaecer(), "tooltip": dica}},
            {"transform": [ultimo, {"filter": "datum['M\u00eas'] == datum.ultimo"}],
             "mark": {"type": "text", "align": "left", "dx": 5, "fontSize": 10, "fontWeight": "bold"},
             "encoding": {"x": x, "y": y, "text": {"field": "veiculo"}, "color": cor}}]}
