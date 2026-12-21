"""Relatório (PBIR) do painel: estrutura das páginas, trilho, faixa de placar, gaveta e visuais.

Usa só tipos de visual cujo formato foi conferido num relatório salvo pelo Power BI Desktop (projetos
CortesNordeste e carro-eletrico-x-combustao): segmentação, caixa de texto, botão, Deneb e HTML Content.
As specs Deneb ficam em specs.py e specs_paginas.py; as medidas HTML em visuais_html.py.
"""

import json
import shutil
from pathlib import Path

import conclusoes
import rodapes
import specs
import specs_paginas
import visuais_html as H
from modelo import MEDIA_H1, RECIFE_ROTULO, TRAJETORIA_PADRAO, uid

DENEB = "deneb7E15AEF80B9E4D4F8E12924291ECE89A"
HTMLC = "htmlContent443BE3AD55E043BF878BED274D3A6865"
SCHEMA_VC = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.3.0/schema.json"
SCHEMA_PG = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.4.0/schema.json"
MED = "_Medidas"

INK, CINZA, CINZA_CLARO, BORDA, AMARELO, AMARELO_ESCURO = "#191919", "#605E5C", "#A19F9D", "#E1DFDD", "#F2C811", "#967100"
CANVAS, GRAFITE = "#F6F5F3", "#3C3C41"

PAGINAS = [  # nome interno, rótulo no trilho, rótulo de seção, pergunta da página
    ("curva", "A curva", "1 · A CURVA", "A quantidade de motos acompanha a renda dos países?"),
    ("trajetorias", "Trajetórias", "2 · TRAJETÓRIAS", "Quando um país enriquece, ele perde motos?"),
    ("razao", "Moto ou carro", "3 · MOTO OU CARRO", "Onde a moto ocupa o lugar do carro?"),
    ("municipios", "Municípios", "4 · BRASIL POR MUNICÍPIO", "Município mais pobre tem mais moto na frota?"),
    ("recife", "Recife", "5 · RECIFE EM FOCO", "Como a frota de motos do Recife cresceu desde 2013?"),
    ("como_ler", "Como ler", "6 · COMO LER", "Método, limites, definições e fontes"),
]
# como ler cada página, numa linha acima dos visuais
LEITURA = {
    "curva": "Se a renda ordenasse os países, os pontos desceriam da esquerda para a direita, perto do tracejado. "
             "Troque o recorte na gaveta de filtros para ver um ano só.",
    "trajetorias": "Cada linha é um país ao longo do tempo. Escolha os países na gaveta de filtros; o Brasil "
                   "aparece em amarelo.",
    "razao": "Acima da linha do 1, mais motos que carros. Países e UFs dividem o eixo da renda, em PPC; o "
             "quadrado é UF.",
    "municipios": "Mais escuro no mapa, mais moto na frota. Na dispersão, a linha preta mostra a tendência entre a "
                  "renda do município e a fatia das motos.",
    "recife": "Troque o município na gaveta de filtros. Os índices começam em 100 em jan/2013 para comparar o "
              "ritmo do município, da UF e do Brasil.",
    "como_ler": "Como o estudo foi feito, o que ele não mostra e de onde vêm os dados.",
}
SIGLA = {"curva": "cu", "trajetorias": "tr", "razao": "ra", "municipios": "mu", "recife": "re", "como_ler": "cl"}
CONTEXTO = {"curva": "curva", "trajetorias": "trajetórias", "razao": "razão", "municipios": "municípios",
            "recife": "recife"}

# Grade: trilho escuro à esquerda (0 a 72), faixa de placar escura no topo (0 a 148), conteúdo claro abaixo.
TRILHO_W, FAIXA_H = 72, 148
X0, Y0, X1, Y1 = 96, 192, 1256, 704  # área de conteúdo; a linha de leitura fica em 164
BTN_FILTROS = (1000, 12, 128, 32)  # ao lado do botão Documentação (1136, 12), que o tour cria


# ----------------------------------------------------------------------------------------------
# Helpers de JSON do PBIR
# ----------------------------------------------------------------------------------------------

def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def s(v):
    return lit("'" + v.replace("'", "''") + "'")


def cor(c):
    return {"solid": {"color": s(c)}}


def proj_m(nome):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": MED}}, "Property": nome}},
            "queryRef": f"{MED}.{nome}", "nativeQueryRef": nome}


def proj_c(ent, nome, ativo=False):
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": ent}}, "Property": nome}},
         "queryRef": f"{ent}.{nome}", "nativeQueryRef": nome}
    if ativo:
        p["active"] = True
    return p


def pad(v):
    return [{"properties": {k: lit(f"{v}D") for k in ("top", "bottom", "left", "right")}}]


def container(titulo=None, fundo=True, borda=True, alt=None, escuro=False, padding=None):
    o = {"title": [{"properties": {"show": lit("true" if titulo else "false"),
                                   **({"text": s(titulo), "fontSize": lit("11D"), "fontColor": cor(INK),
                                       "bold": lit("true")} if titulo else {})}}],
         "background": [{"properties": {"show": lit("true" if fundo else "false"),
                                        **({"color": cor(INK if escuro else "#FFFFFF"),
                                            "transparency": lit("0D")} if fundo else {})}}],
         "border": [{"properties": {"show": lit("true" if borda else "false"),
                                    **({"color": cor(BORDA), "width": lit("1D"), "radius": lit("0D")}
                                       if borda else {})}}],
         "visualHeader": [{"properties": {"show": lit("false")}}]}
    if alt:
        o["general"] = [{"properties": {"altText": s(alt)}}]
    if padding is not None:
        o["padding"] = pad(padding)
    return o


class Pagina:
    def __init__(self, nome, aba, secao, titulo):
        self.nome, self.aba, self.secao, self.titulo = nome, aba, secao, titulo
        self.visuais: list[dict] = []
        self.ordem = 0
        self.largura, self.altura, self.tipo = 1280, 720, None
        self.interacoes: list[dict] = []

    def add(self, nome, x, y, w, h, visual, z=None, tab=True, grupo=None):
        self.ordem += 1
        pos = {"x": x, "y": y, "z": z if z is not None else self.ordem * 100, "height": h, "width": w}
        if tab:
            pos["tabOrder"] = pos["z"]
        v = {"$schema": SCHEMA_VC, "name": nome, "position": pos, "visual": visual}
        if grupo:
            v["parentGroupName"] = grupo
        self.visuais.append(v)

    def grupo(self, nome, rotulo, z, oculto=True):
        self.visuais.append({"$schema": SCHEMA_VC, "name": nome,
                             "position": {"x": 0, "y": 0, "z": z, "height": 720, "width": 1280, "tabOrder": z},
                             "visualGroup": {"displayName": rotulo, "groupMode": "ScaleMode",
                                             "objects": {"background": [{"properties": {"show": lit("false")}}]}},
                             "isHidden": oculto})


def run(t, tam, c, negrito=False):
    return {"value": t, "textStyle": {"fontSize": f"{tam}pt", "fontWeight": "bold" if negrito else "normal",
                                      "color": c}}


def par(*runs, centro=False):
    p = {"textRuns": list(runs)}
    if centro:
        p["horizontalTextAlignment"] = "center"
    return p


def textbox(paragrafos, fundo=None, alt=None):
    co = container(None, fundo=bool(fundo), borda=False, alt=alt, padding=0)
    if fundo:
        co["background"] = [{"properties": {"show": lit("true"), "color": cor(fundo), "transparency": lit("0D")}}]
    return {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paragrafos}}]},
            "visualContainerObjects": co, "drillFilterOtherVisuals": True}


def bloco(c):
    """Retângulo de cor sólida (caixa de texto vazia com fundo)."""
    return textbox([par(run(" ", 4, c))], fundo=c)


def botao_pagina(texto, destino, ativo):
    return {"visualType": "actionButton",
            "objects": {
                "icon": [{"properties": {"shapeType": s("blank")}, "selector": {"id": "default"}}],
                "text": [{"properties": {"show": lit("true")}},
                         {"properties": {"text": s(texto), "fontColor": cor("#FFFFFF" if ativo else CINZA_CLARO),
                                         "fontSize": lit("9D"), "bold": lit("true" if ativo else "false")},
                          "selector": {"id": "default"}}],
                "outline": [{"properties": {"show": lit("false")}}],
                "fill": [{"properties": {"show": lit("false")}}]},
            "visualContainerObjects": {
                **container(None, fundo=False, borda=False, padding=0),
                "general": [{"properties": {"altText": s(f"Ir para a página {texto}")}}],
                "visualLink": [{"properties": {"show": lit("true"), "type": s("PageNavigation"),
                                               "navigationSection": s(destino)}}]},
            "drillFilterOtherVisuals": True}


def botao_acao(texto, acao, fundo=None, cor_texto=INK, tam=10, transp=0, medida_texto=None, alt=None):
    """acao: ('Bookmark', nome) ou ('ClearAllSlicers', None)."""
    t = {"text": {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": MED}}, "Property": medida_texto}}}
         if medida_texto else s(texto or ""), "fontColor": cor(cor_texto), "fontSize": lit(f"{tam}D"),
         "bold": lit("true")}
    tipo, destino = acao
    link = {"show": lit("true"), "type": s(tipo)}
    if destino:
        link["bookmark"] = s(destino)
    return {"visualType": "actionButton",
            "objects": {
                "icon": [{"properties": {"shapeType": s("blank")}, "selector": {"id": "default"}}],
                "text": [{"properties": {"show": lit("true" if (texto or medida_texto) else "false")}},
                         {"properties": t, "selector": {"id": "default"}}],
                "outline": [{"properties": {"show": lit("false")}}],
                "fill": [{"properties": {"show": lit("true" if fundo else "false")}}]
                + ([{"properties": {"fillColor": cor(fundo), "transparency": lit(f"{transp}D")},
                     "selector": {"id": "default"}}] if fundo else [])},
            "visualContainerObjects": {**container(None, fundo=False, borda=False, padding=0, alt=alt),
                                       "visualLink": [{"properties": link}]},
            "drillFilterOtherVisuals": True}


def filtro_padrao(tabela, coluna, valores):
    """Seleção inicial da segmentação (objects.general.filter). valores: literais do PBIR ("'Brasil'", "2022L")."""
    return {"filter": {"Version": 2, "From": [{"Name": "t", "Entity": tabela, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}},
                                                       "Property": coluna}}],
                           "Values": [[{"Literal": {"Value": v}}] for v in valores]}}}]}}


def slicer(tabela, coluna, modo="Dropdown", unico=False, sync=None, alt=None, padrao=None, cabecalho=True):
    """unico: seleção única obrigatória. Com ela o Power BI escolhe o primeiro item da lista quando nada está
    escolhido, então toda lista de seleção única leva o valor padrão em `padrao`."""
    objs = {"data": [{"properties": {"mode": s(modo)}}],
            "header": [{"properties": {"show": lit("true"), "fontColor": cor(CINZA), "textSize": lit("9D")}}
                       if cabecalho else {"properties": {"show": lit("false")}}],
            "general": [{"properties": {"filter": filtro_padrao(tabela, coluna, padrao)} if padrao else {}}]}
    if unico:
        objs["selection"] = [{"properties": {"strictSingleSelect": lit("true")}}]
    v = {"visualType": "slicer",
         "query": {"queryState": {"Values": {"projections": [proj_c(tabela, coluna, ativo=True)]}}},
         "objects": objs,
         "visualContainerObjects": {**container(None, fundo=False, borda=False, alt=alt or f"Filtro de {coluna}"),
                                    "padding": [{"properties": {"top": lit("0D"), "bottom": lit("4D"),
                                                                "left": lit("0D"), "right": lit("0D")}}]},
         "drillFilterOtherVisuals": True}
    if sync:
        v["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
    return v


def html_visual(nome_medida, css, titulo=None, alt=None, escuro=False, borda=True, padding=None, fundo=True):
    return {"visualType": HTMLC,
            "query": {"queryState": {"content": {"projections": [proj_m(nome_medida)]}}},
            "objects": {"compatibility": [{"properties": {"legacyRendering": lit("false")}}],
                        "stylesheet": [{"properties": {"stylesheet": s(css)}}]},
            "visualContainerObjects": container(titulo, fundo=fundo, borda=borda and not escuro, alt=alt,
                                                escuro=escuro, padding=padding),
            "drillFilterOtherVisuals": True}


PAD_DENEB = 8


def deneb_visual(campos, spec, titulo, alt, selecao=False, realce=False, dica=None, svg=True):
    """selecao: clicar filtra/realça os outros visuais (__selected__ na spec).
    realce: recebe o realce cruzado dos outros visuais (campos <medida>__highlightStatus na spec).
    dica: nome interno da página de dica de ferramenta. svg=False: canvas, para milhares de pontos."""
    vega = {"jsonSpec": s(json.dumps(spec, ensure_ascii=False, indent=2)),
            "jsonConfig": s(json.dumps(specs.DENEB_CFG, ensure_ascii=False, indent=2)),
            "provider": s("vegaLite"), "renderMode": s("svg" if svg else "canvas"), "enableTooltips": lit("true")}
    if selecao:
        vega["enableSelection"] = lit("true")
        vega["selectionMaxDataPoints"] = lit("250D")
    if realce:
        vega["enableHighlight"] = lit("true")
    co = container(titulo, alt=alt, padding=PAD_DENEB)  # padding explícito: a área do gráfico não depende do padrão
    if dica:
        co["visualTooltip"] = [{"properties": {"show": lit("true"), "section": s(dica)}}]
    return {"visualType": DENEB, "query": {"queryState": {"dataset": {"projections": campos}}},
            "objects": {"vega": [{"properties": vega}], "developer": [{"properties": {"locale": s("pt-BR")}}]},
            "visualContainerObjects": co, "drillFilterOtherVisuals": True}


# ----------------------------------------------------------------------------------------------
# Moldura: trilho, faixa de placar e gaveta de filtros
# ----------------------------------------------------------------------------------------------

GAVETA, GAVETA_X, GAVETA_W, Z_GAVETA = "filtros_gaveta", 920, 360, 40000
NOTA_TESTES = "Os testes do pré-registro foram calculados uma vez e não mudam com os filtros; o resto muda."
NOTA_GAVETA = {
    "curva": "O recorte vale também para a página Moto ou carro. " + NOTA_TESTES,
    "trajetorias": "Os seis países da lista inicial são os do briefing; acrescente ou tire à vontade. " + NOTA_TESTES,
    "razao": "O recorte vale também para a página A curva. A renda das UFs só existe de 2013 a 2023. "
             + NOTA_TESTES,
    "municipios": "O PIB municipal vai até 2023; 2026 é parcial, até o último mês publicado. " + NOTA_TESTES,
    "recife": "Qualquer município do Brasil pode entrar no lugar do Recife; a UF acompanha.",
}
# (nome, tabela, coluna, rótulo, modo, único, sincronia, padrão)
G_RECORTE = ("filtro_recorte", "Recortes da curva", "Recorte", "Recorte: média do H1 ou um ano", "Dropdown", True,
             "Recorte", [f"'{MEDIA_H1}'"])
G_DESTAQUE = ("filtro_destaque", "Países", "Destaque", "Destacados ou outros", "Dropdown", False, None, None)
G_GRUPO = ("filtro_grupo", "Países", "Grupo de renda", "Grupo de renda (destacados)", "Dropdown", False, None, None)
G_PAISES = ("filtro_paises", "Países", "País", "Países", "Dropdown", False, None,
            [f"'{n}'" for n in TRAJETORIA_PADRAO])
G_GRUPO_TR = ("filtro_grupo_tr", "Países", "Grupo de renda", "Grupo de renda (destacados)", "Dropdown", False, None,
              None)
G_LUGAR = ("filtro_lugar", "Lugares", "Lugar", "Países e UFs", "Dropdown", False, None, None)
G_ANO_MUN = ("filtro_ano_mun", "Municípios por ano", "Ano", "Ano (frota de dezembro)", "Dropdown", True, None,
             ["2022L"])
G_REGIAO = ("filtro_regiao", "Municípios", "Região", "Região", "Dropdown", False, None, None)
G_UF = ("filtro_uf", "Municípios", "UF", "UF", "Dropdown", False, None, None)
G_MUNICIPIO = ("filtro_municipio", "Municípios", "Município (UF)", "Município em foco", "Dropdown", True, None,
               [f"'{RECIFE_ROTULO}'"])


def moldura(p: Pagina, placar: str | None, contexto=True, gaveta_itens=None):
    """Trilho escuro com as páginas, faixa de placar com a pergunta da página, o placar e os botões."""
    p.add("trilho", 0, 0, TRILHO_W, 720, bloco(INK), tab=False)
    p.add("faixa", TRILHO_W, 0, 1280 - TRILHO_W, FAIXA_H, bloco(INK), tab=False)
    p.add("marca", 0, 10, TRILHO_W, 80, html_visual("html Logo", H.CSS_LOGO, fundo=False, borda=False, padding=0,
                                                     alt="Dome Analytics"), tab=False)
    for k, (nome, aba, _, _) in enumerate(PAGINAS):
        y = 104 + k * 60
        p.add(f"nav_{nome}", 0, y, TRILHO_W, 52, botao_pagina(aba, nome, nome == p.nome))
        if nome == p.nome:
            p.add("nav_ativa", 0, y + 8, 3, 36, bloco(AMARELO), tab=False)
    p.add("secao", X0, 18, 520, 20, textbox([par(run(p.secao, 8, AMARELO, True))]), tab=False)
    p.add("titulo", X0, 38, 520, 60, textbox([par(run(p.titulo, 16, "#FFFFFF", True))],
                                             alt=f"Título da página: {p.titulo}"))
    if contexto:
        p.add("contexto", X0, 104, 520, 36, html_visual(f"html Contexto {CONTEXTO[p.nome]}", H.CSS_CTX, fundo=False,
                                                         borda=False, padding=0, alt="Recorte e filtros em uso"))
    p.add("leitura", X0, 164, X1 - X0, 22, textbox([par(run(LEITURA[p.nome], 9, CINZA))],
                                                   alt=f"Como ler: {LEITURA[p.nome]}"))
    if placar:
        p.add("placar", 632, 52, 624, 88, html_visual(placar, H.CSS_PLACAR, fundo=False, borda=False, padding=0,
                                                       alt="Placar com os números principais da página"))
    if gaveta_itens:
        p.add("filtros_botao", *BTN_FILTROS, botao_acao(None, ("Bookmark", f"filtros_{SIGLA[p.nome]}_abrir"),
                                                        fundo=GRAFITE, cor_texto="#FFFFFF",
                                                        medida_texto="Filtros · botão", alt="Abrir os filtros"),
              z=20100)
        gaveta(p, gaveta_itens)


def rotulo(p: Pagina, nome, x, y, w, texto, z=None, grupo=None):
    p.add(f"rotulo_{nome}", x, y, w, 20, textbox([par(run(texto, 9, INK, True))]), z=z, tab=False, grupo=grupo)


def gaveta(p: Pagina, itens):
    """Gaveta de filtros à direita (formato C/E de filtros-menus.md): começa oculta e abre pelo botão Filtros.
    itens: (nome, tabela, coluna, rótulo, modo, único, sincronia, padrão)."""
    sg, g, z = SIGLA[p.nome], GAVETA, Z_GAVETA
    fechar = f"filtros_{sg}_fechar"
    p.grupo(g, "Gaveta de filtros", z)
    p.add("filtros_veu", 0, 0, GAVETA_X, 720, botao_acao(None, ("Bookmark", fechar), fundo=INK, transp=45,
                                                          alt="Fechar os filtros"), z=z + 1, grupo=g)
    p.add("filtros_painel", GAVETA_X, 0, GAVETA_W, 720, bloco("#FFFFFF"), z=z + 2, tab=False, grupo=g)
    p.add("filtros_filete", GAVETA_X, 0, GAVETA_W, 4, bloco(AMARELO), z=z + 3, tab=False, grupo=g)
    px, pw = GAVETA_X + 24, GAVETA_W - 48
    p.add("filtros_titulo", px, 24, pw - 40, 48, textbox([par(run("FILTROS", 9, AMARELO_ESCURO, True)),
                                                          par(run("Valem para esta página", 10, CINZA))]),
          z=z + 4, tab=False, grupo=g)
    p.add("filtros_fechar", GAVETA_X + GAVETA_W - 56, 24, 32, 32,
          botao_acao("✕", ("Bookmark", fechar), cor_texto=CINZA, tam=11, alt="Fechar os filtros"), z=z + 50, grupo=g)
    yy = 88
    for k, (nome, tab, col, rot, modo, unico, sync, padrao) in enumerate(itens):
        alto = 68
        rotulo(p, nome, px, yy, pw, rot, z=z + 10 + k, grupo=g)
        p.add(nome, px, yy + 22, pw, alto, slicer(tab, col, modo, unico, sync, padrao=padrao, cabecalho=False),
              z=z + 20 + k, grupo=g)
        yy += 22 + alto + 12
    yy += 6
    p.add("filtros_limpar", px, yy, 150, 34, botao_acao("Limpar filtros", ("ClearAllSlicers", None),
                                                        alt="Limpar os filtros"), z=z + 51, grupo=g)
    p.add("filtros_ok", px + pw - 150, yy, 150, 34, botao_acao("Ver resultado", ("Bookmark", fechar), fundo=AMARELO,
                                                               alt="Fechar os filtros e ver o resultado"),
          z=z + 52, grupo=g)
    p.add("filtros_nota", px, yy + 52, pw, 90, textbox([par(run(NOTA_GAVETA[p.nome], 9, CINZA))]), z=z + 53,
          tab=False, grupo=g)


# ----------------------------------------------------------------------------------------------
# Campos dos visuais
# ----------------------------------------------------------------------------------------------

C_PAIS = [proj_c("Países", "País"), proj_c("Países", "Destaque")]
M_CURVA = ["Motos por mil (país)", "PIB PPC (país)", "Estimativa do H1", "Intercepto do H1"]
C_TESTE = [proj_c("Rótulos dos testes", "Teste"), proj_c("Rótulos dos testes", "ordem_teste")]
M_TESTE = ["Estimativa do teste", "IC inferior do teste", "IC superior do teste", "p do teste", "n do teste",
           "Estatística do teste", "Grupo do teste", "Hipótese do teste", "Resultado do teste"]
C_ANO = [proj_c("Países", "País"), proj_c("Países por ano", "Ano")]
M_ANO = ["Motos por mil (ano)", "PIB PPC (ano)", "Carros por mil (ano)"]
C_LUGAR = [proj_c("Lugares", c) for c in ("Lugar", "chave", "tipo", "destaque")]
M_LUGAR = ["Razão moto/carro", "PIB PPC (lugar)", "Motos por mil (lugar)", "Carros por mil (lugar)"]
C_MUN = [proj_c("Municípios", c) for c in ("Município (UF)", "UF", "Região")]
C_MUN_MAPA = C_MUN + [proj_c("Municípios", "latitude"), proj_c("Municípios", "longitude")]
M_MUN = ["Participação das motos", "PIB per capita municipal", "Motos por mil hab. (municípios)",
         "População (municípios)"]
C_MES = [proj_c("Meses", "Mês")]
M_INDICES = [f"Índice de {v} {g}" for v in ("motos", "automóveis") for g in ("no município", "na UF", "no Brasil")] \
    + ["Município em foco"]

DICAS = [("dica_pais", "Dica: país", "html Dica país", 300, 236),
         ("dica_municipio", "Dica: município", "html Dica município", 300, 250)]


# ----------------------------------------------------------------------------------------------
# Páginas
# ----------------------------------------------------------------------------------------------

TITULO_H = 30  # altura do título 11 pt do contêiner até o gráfico (medido no Desktop: ~25 px)
COMPOSTAS = ("facet", "repeat", "concat", "hconcat", "vconcat")


def tamanho_explicito(visual, w, h):
    """Escreve width e height da spec Deneb a partir da área do visual (menos padding, título e 8 px de folga).
    Sem tamanho, o Vega-Lite usa 20 px por faixa num eixo de categorias (nominal ou ordinal) e o Deneb põe
    barra de rolagem quando as faixas não cabem: foi o que aconteceu com as florestas da página Acaso. Spec
    composta (facet, concat) já calcula o próprio tamanho e fica como está."""
    prop = visual["objects"]["vega"][0]["properties"]["jsonSpec"]
    spec = json.loads(prop["expr"]["Literal"]["Value"][1:-1].replace("''", "'"))
    if any(k in spec for k in COMPOSTAS):
        return
    spec.setdefault("width", int(w - 2 * PAD_DENEB - 8))
    spec.setdefault("height", int(h - 2 * PAD_DENEB - TITULO_H - 8))
    prop["expr"]["Literal"]["Value"] = s(json.dumps(spec, ensure_ascii=False, indent=2))["expr"]["Literal"]["Value"]


def cartao():
    """Moldura do cartão: caixa de texto vazia com fundo branco e a borda padrão, atrás do gráfico e do rodapé."""
    v = textbox([par(run(" ", 4, "#FFFFFF"))], fundo="#FFFFFF")
    v["visualContainerObjects"]["border"] = container()["border"]
    return v


def grafico(p: Pagina, nome: str, x, y, w, h, visual):
    """Cartão com o gráfico em cima e o "Como ler este gráfico" embaixo, na mesma moldura; h é a altura do cartão.
    O gráfico perde fundo e borda próprios e fica por cima da moldura cartao_<nome>."""
    hr = rodapes.altura(nome, w)
    if visual["visualType"] == DENEB:
        tamanho_explicito(visual, w, h - hr)
    p.add(f"cartao_{nome}", x, y, w, h, cartao(), tab=False)
    co = visual["visualContainerObjects"]
    co["background"] = [{"properties": {"show": lit("false")}}]
    co["border"] = [{"properties": {"show": lit("false")}}]
    p.add(nome, x, y, w, h - hr, visual)
    p.add(f"rodape_{nome}", x + rodapes.MARGEM, y + h - hr, w - 2 * rodapes.MARGEM, hr - rodapes.MARGEM, html_visual(
        rodapes.nome_medida(nome), rodapes.CSS_RODAPE, fundo=False, borda=False, padding=0,
        alt=f"Como ler este gráfico: {nome}"))


def conclusao(p: Pagina, medida_html: str, x, y, w, h):
    """Bloco "O que isso quer dizer": a interpretação da página, montada por medida no contexto atual."""
    p.add("conclusao", x, y, w, h, html_visual(
        medida_html, conclusoes.CSS_CONCLUSAO, padding=0,
        alt="O que isso quer dizer: interpretação do resultado do estudo e do filtro atual"))


def pagina_curva(p: Pagina):
    """Página modelo: placar na faixa, a curva dos países (herói), a conclusão e a floresta do H1."""
    moldura(p, "html Placar curva", gaveta_itens=[G_RECORTE, G_DESTAQUE, G_GRUPO])
    grafico(p, "curva", X0, Y0, 700, Y1 - Y0, deneb_visual(
        C_PAIS + [proj_m(m) for m in M_CURVA], specs.curva_paises(),
        "Motos por mil habitantes e renda, um ponto por país",
        "Dispersão com o PIB per capita PPC no eixo horizontal e as motos por mil habitantes no vertical, os dois "
        "em escala log, um ponto por país, com a reta do teste H1", selecao=True, realce=True, dica="dica_pais"))
    conclusao(p, "html Conclusão curva", X0 + 716, Y0, X1 - X0 - 716, 212)
    grafico(p, "floresta_h1", X0 + 716, Y0 + 228, X1 - X0 - 716, Y1 - Y0 - 228, deneb_visual(
        C_TESTE + [proj_m(m) for m in M_TESTE], specs.floresta_testes("H1"), "H1 e as robustezes, países",
        "Gráfico de floresta com a estimativa e o intervalo de 95 % de cada teste do H1, contra a linha do zero"))
    p.interacoes = [{"source": "curva", "target": "floresta_h1", "type": "NoFilter"}]


def pagina_trajetorias(p: Pagina):
    moldura(p, "html Placar trajetórias", gaveta_itens=[G_PAISES, G_GRUPO_TR])
    grafico(p, "trajetorias", X0, Y0, 640, Y1 - Y0, deneb_visual(
        C_ANO + [proj_m(m) for m in M_ANO], specs.trajetorias(), "Motos por mil habitantes, de 1994 a 2025",
        "Linhas com as motos por mil habitantes de cada país escolhido, ano a ano", selecao=True, realce=True,
        dica="dica_pais"))
    conclusao(p, "html Conclusão trajetórias", X0 + 656, Y0, X1 - X0 - 656, 196)
    grafico(p, "caminhos", X0 + 656, Y0 + 212, X1 - X0 - 656, Y1 - Y0 - 212, deneb_visual(
        C_ANO + [proj_m(m) for m in ("Motos por mil (ano)", "PIB PPC (ano)")], specs.caminhos(),
        "O caminho de cada país no plano renda × motos",
        "Caminho de cada país escolhido, ano a ano, com a renda no eixo horizontal e as motos por mil no vertical",
        selecao=True, realce=True, dica="dica_pais"))
    p.interacoes = [{"source": "trajetorias", "target": "caminhos", "type": "HighlightFilter"},
                    {"source": "caminhos", "target": "trajetorias", "type": "HighlightFilter"}]


def pagina_razao(p: Pagina):
    moldura(p, "html Placar razão", gaveta_itens=[G_RECORTE, G_LUGAR])
    grafico(p, "razao", X0, Y0, 740, Y1 - Y0, deneb_visual(
        C_LUGAR + [proj_m(m) for m in M_LUGAR], specs_paginas.razao_lugares(),
        "Motos por carro e renda: países e UFs no mesmo eixo",
        "Dispersão com o PIB per capita PPC no eixo horizontal e as motos por carro no vertical, com países em "
        "círculo e UFs em quadrado", selecao=True))
    conclusao(p, "html Conclusão razão", X0 + 756, Y0, X1 - X0 - 756, 268)
    p.add("ranking", X0 + 756, Y0 + 284, X1 - X0 - 756, Y1 - Y0 - 284, html_visual(
        "html Ranking razão", H.CSS_TEXTO, "Onde há mais motos por carro", padding=10,
        alt="Tabela com os oito países ou UFs com mais motos por carro no recorte"))


def pagina_municipios(p: Pagina):
    moldura(p, "html Placar municípios", gaveta_itens=[G_ANO_MUN, G_REGIAO, G_UF])
    grafico(p, "mapa", X0, Y0, 440, Y1 - Y0, deneb_visual(
        C_MUN_MAPA + [proj_m(m) for m in M_MUN], specs_paginas.mapa_municipios(),
        "Participação das motos na frota", "Mapa de pontos com um ponto por município, colorido pela "
        "participação das motos na frota", dica="dica_municipio", svg=False))
    grafico(p, "dispersao_municipios", X0 + 456, Y0, X1 - X0 - 456, 312, deneb_visual(
        C_MUN + [proj_m(m) for m in M_MUN], specs_paginas.dispersao_municipios(),
        "Participação das motos e PIB per capita, um ponto por município",
        "Dispersão com o PIB per capita municipal no eixo horizontal, em escala log, e a participação das motos "
        "na frota no vertical, com a linha de tendência", dica="dica_municipio", svg=False))
    conclusao(p, "html Conclusão municípios", X0 + 456, Y0 + 328, X1 - X0 - 456, Y1 - Y0 - 328)


def pagina_recife(p: Pagina):
    moldura(p, "html Placar recife", gaveta_itens=[G_MUNICIPIO])
    grafico(p, "frota_municipio", X0, Y0, 560, 300, deneb_visual(
        C_MES + [proj_m(m) for m in ("Motos no município", "Automóveis no município", "Ciclomotores no município",
                                     "Município em foco")], specs_paginas.frota_municipio(),
        "Motos e automóveis no município, mês a mês",
        "Linhas com as motos e os automóveis registrados no município, de jan/2013 ao último mês"))
    grafico(p, "indices", X0 + 576, Y0, X1 - X0 - 576, 300, deneb_visual(
        C_MES + [proj_m(m) for m in M_INDICES], specs_paginas.indices_frota(),
        "Ritmo de crescimento: município, UF e Brasil",
        "Linhas com o índice de motos e de automóveis do município, da UF e do Brasil, com jan/2013 = 100"))
    conclusao(p, "html Conclusão recife", X0, Y0 + 316, 560, Y1 - Y0 - 316)
    p.add("comparacao", X0 + 576, Y0 + 316, X1 - X0 - 576, Y1 - Y0 - 316, html_visual(
        "html Comparação recife", H.CSS_TEXTO, "Município, UF e Brasil", padding=10,
        alt="Tabela com as motos e os automóveis do município, da UF e do Brasil de jan/2013 ao último mês"))


def pagina_como_ler(p: Pagina):
    moldura(p, None, contexto=False, gaveta_itens=None)
    conclusao(p, "html Conclusão como ler", X0, Y0, 380, 140)
    p.add("testes", X0 + 396, Y0, X1 - X0 - 396, 252, html_visual(
        "html Tabela de testes", H.CSS_LER, "Os 11 testes do pré-registro, como saíram", padding=8,
        alt="Tabela com os 11 testes do pré-registro: estimativa, intervalo de 95 %, p-valor e tamanho da amostra"))
    p.add("limites", X0, Y0 + 156, 380, Y1 - Y0 - 156, html_visual(
        "html Limites", H.CSS_LER, padding=14, alt="O que o estudo não mostra: associação, faixa de renda, Brasil "
                                                   "e UFs, Recife"))
    p.add("metodo", X0 + 396, Y0 + 268, 492, Y1 - Y0 - 268, html_visual(
        "html Método", H.CSS_LER, padding=14, alt="Pergunta, definições e testes do estudo"))
    p.add("fontes", X0 + 904, Y0 + 268, X1 - X0 - 904, Y1 - Y0 - 268, html_visual(
        "html Fontes", H.CSS_LER, padding=12, alt="Fontes dos dados e licenças"))


def montar_paginas() -> list[Pagina]:
    P = {nome: Pagina(nome, aba, secao, tit) for nome, aba, secao, tit in PAGINAS}
    pagina_curva(P["curva"])
    pagina_trajetorias(P["trajetorias"])
    pagina_razao(P["razao"])
    pagina_municipios(P["municipios"])
    pagina_recife(P["recife"])
    pagina_como_ler(P["como_ler"])
    return [P[n] for n, _, _, _ in PAGINAS]


def paginas_dica() -> list[Pagina]:
    out = []
    for nome, titulo, medida_html, w, h in DICAS:
        p = Pagina(nome, titulo, titulo, titulo)
        p.largura, p.altura, p.tipo = w, h, "Tooltip"
        p.add("dica", 0, 0, w, h, html_visual(medida_html, H.CSS_DICA, fundo=True, borda=False, padding=0,
                                               escuro=True, alt=titulo))
        out.append(p)
    return out


# ----------------------------------------------------------------------------------------------
# Gravação
# ----------------------------------------------------------------------------------------------

def gravar(pasta_rp: Path, nome_modelo: str, pasta_tema: Path):
    if pasta_rp.exists():
        shutil.rmtree(pasta_rp)
    d = pasta_rp / "definition"
    (d / "pages").mkdir(parents=True)

    def jw(p: Path, o):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(o, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    jw(pasta_rp / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/"
                   "schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{nome_modelo}.SemanticModel"}}})
    jw(pasta_rp / ".platform", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/"
                   "schema.json",
        "metadata": {"type": "Report", "displayName": nome_modelo},
        "config": {"version": "2.0", "logicalId": uid("report")}})
    jw(d / "version.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/"
                   "1.0.0/schema.json",
        "version": "2.0.0"})
    rv = {"visual": "1.8.97", "report": "2.0.97", "page": "1.3.97"}
    jw(d / "report.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.0.0/"
                   "schema.json",
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": rv, "type": "SharedResources"},
                            "customTheme": {"name": "DomeAnalytics.json", "reportVersionAtImport": rv,
                                            "type": "RegisteredResources"}},
        "objects": {"outspacePane": [{"properties": {"expanded": lit("false")}}]},
        "publicCustomVisuals": [DENEB, HTMLC],
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "DomeAnalytics.json", "path": "DomeAnalytics.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True}})
    sr = pasta_rp / "StaticResources"
    (sr / "SharedResources" / "BaseThemes").mkdir(parents=True)
    (sr / "RegisteredResources").mkdir(parents=True)
    shutil.copy(pasta_tema / "CY24SU10.json", sr / "SharedResources" / "BaseThemes" / "CY24SU10.json")
    shutil.copy(pasta_tema / "DomeAnalytics.json", sr / "RegisteredResources" / "DomeAnalytics.json")

    paginas = montar_paginas()
    dicas = paginas_dica()
    jw(d / "pages" / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/"
                   "1.0.0/schema.json",
        "pageOrder": [p.nome for p in paginas + dicas], "activePageName": paginas[0].nome})
    for p in paginas + dicas:
        pg = {"$schema": SCHEMA_PG, "name": p.nome, "displayName": p.aba,
              "displayOption": "ActualSize" if p.tipo else "FitToPage", "height": p.altura, "width": p.largura}
        if p.tipo:
            pg["type"] = p.tipo
        else:
            pg["objects"] = {"background": [{"properties": {"color": cor(CANVAS), "transparency": lit("0D")}}]}
        # a troca de página é pelo trilho do próprio relatório: só a primeira página fica na lista do Power BI
        if p.tipo or p.nome != paginas[0].nome:
            pg["visibility"] = "HiddenInViewMode"
        if p.interacoes:
            pg["visualInteractions"] = p.interacoes
        jw(d / "pages" / p.nome / "page.json", pg)
        for v in p.visuais:
            jw(d / "pages" / p.nome / "visuals" / v["name"] / "visual.json", v)
    return paginas
