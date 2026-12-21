"""Medidas numéricas do painel (DAX).

Grãos: país (páginas A curva e Trajetórias), lugar = país ou UF (Moto ou carro), município (Brasil por município),
mês (Recife em foco) e teste do pré-registro. As tabelas Recortes da curva e Lugares são soltas: as medidas leem
a escolha com SELECTEDVALUE e passam o filtro com TREATAS.
"""

from modelo import MEDIA_H1, TESTES, dax_txt, medida

# Testes: medida por código e campo da gold
CAMPOS_TESTE = [("Estimativa", "valor", "0.000"), ("IC inferior", "ic_inf", "0.000"),
                ("IC superior", "ic_sup", "0.000"), ("p", "p", "0.000"), ("n", "n", "#,0")]

# Recife em foco: geografia (sufixo, filtro DAX) e veículo (nome, coluna da Frota mensal)
GEOS = [("no município", None),
        ("na UF", "REMOVEFILTERS ( 'Municípios' ),\n        'Frota mensal'[uf] = _uf"),
        ("no Brasil", "REMOVEFILTERS ( 'Municípios' )")]
VEICULOS = [("Motos", "motos"), ("Automóveis", "automoveis"), ("Ciclomotores", "ciclomotor"), ("Frota", "total")]

ANOS_RECORTE_PAIS = ("FILTER (\n        ALL ( 'Países por ano'[Ano] ),\n"
                     "        IF ( _a = 0, 'Países por ano'[Ano] >= 2015 && 'Países por ano'[Ano] <= 2019, "
                     "'Países por ano'[Ano] = _a )\n    )")
ANOS_RECORTE_MUN = ("FILTER (\n        ALL ( 'Municípios por ano'[Ano] ),\n"
                    "        IF ( _a = 0, 'Municípios por ano'[Ano] >= 2015 && 'Municípios por ano'[Ano] <= 2019, "
                    "'Municípios por ano'[Ano] = _a )\n    )")


def ols(tabela: str, x: str, y: str, saida: str, minimo: int = 3) -> str:
    """Regressão de ln(y) em ln(x) (ou correlação) sobre as linhas de `tabela` com x e y positivos.
    saida: 'b' (inclinação), 'r' (correlação) ou 'n' (pontos usados)."""
    corpo = (f"VAR _t =\n    FILTER (\n        ADDCOLUMNS ( {tabela}, \"@x\", {x}, \"@y\", {y} ),\n"
             "        [@x] > 0 && [@y] > 0\n    )\n"
             "VAR _l = ADDCOLUMNS ( _t, \"@lx\", LN ( MAX ( [@x], 0.000001 ) ), \"@ly\", LN ( MAX ( [@y], 0.000001 ) ) )\n"
             "VAR _n = COUNTROWS ( _l )\n"
             "VAR _mx = AVERAGEX ( _l, [@lx] )\n"
             "VAR _my = AVERAGEX ( _l, [@ly] )\n"
             "VAR _sxy = SUMX ( _l, ( [@lx] - _mx ) * ( [@ly] - _my ) )\n"
             "VAR _sxx = SUMX ( _l, ( [@lx] - _mx ) ^ 2 )\n"
             "VAR _syy = SUMX ( _l, ( [@ly] - _my ) ^ 2 )\n"
             "RETURN\n")
    if saida == "n":
        return corpo + "    _n"
    if saida == "b":
        return corpo + f"    IF ( _n >= {minimo}, DIVIDE ( _sxy, _sxx ) )"
    return corpo + f"    IF ( _n >= {minimo}, DIVIDE ( _sxy, SQRT ( _sxx * _syy ) ) )"


def medidas() -> list[str]:
    M = []

    def add(nome, expr, fmt=None, pasta=None, desc=None, oculta=False):
        M.append(medida(nome, expr, fmt, pasta, desc, oculta))

    # ------------------------------------------------------------------ países: recorte da curva
    P = "Países"
    add("Ano da curva", "SELECTEDVALUE ( 'Recortes da curva'[ano_recorte], 0 )", "0", P,
        "Ano escolhido no recorte; 0 = média de 2015 a 2019, a amostra do teste H1")
    add("Recorte da curva (texto)", f"SELECTEDVALUE ( 'Recortes da curva'[Recorte], {dax_txt(MEDIA_H1)} )", None, P,
        "Recorte escolhido, em texto")
    for nome, media, coluna, fmt, desc in [
            ("Motos por mil (país)", "motos_media", "motos_por_mil", "#,0.0", "Motos por mil habitantes"),
            ("Carros por mil (país)", "carros_media", "carros_por_mil", "#,0.0", "Carros por mil habitantes"),
            ("PIB PPC (país)", "pib_media", "pib_ppc", "#,0", "PIB per capita PPC (US$ internacional de 2021)")]:
        add(nome,
            "VAR _a = [Ano da curva]\nRETURN\n"
            f"    IF (\n        _a = 0,\n        AVERAGE ( 'Amostra do H1'[{media}] ),\n"
            f"        CALCULATE ( AVERAGE ( 'Países por ano'[{coluna}] ), 'Países por ano'[Ano] = _a )\n    )",
            fmt, P, f"{desc} no recorte: média de 2015 a 2019 dos países do H1 ou o valor do ano escolhido "
                    "(com vários países, a média simples deles)")
    pontos = "VALUES ( 'Países'[iso3] )"
    add("Países na curva", ols(pontos, "[PIB PPC (país)]", "[Motos por mil (país)]", "n"), "#,0", P,
        "Países com motos e PIB no recorte (os pontos da curva)")
    add("Inclinação no recorte", ols(pontos, "[PIB PPC (país)]", "[Motos por mil (país)]", "b"), "+0.00;-0.00;0.00", P,
        "b de ln(motos por mil) contra ln(PIB PPC) nos países do recorte e do filtro, mínimos quadrados simples")
    add("Correlação no recorte", ols(pontos, "[PIB PPC (país)]", "[Motos por mil (país)]", "r"), "+0.00;-0.00;0.00", P,
        "r entre ln(motos por mil) e ln(PIB PPC) nos países do recorte e do filtro")
    for nome, base in [("Motos por mil do Brasil", "Motos por mil (país)"), ("PIB PPC do Brasil", "PIB PPC (país)")]:
        add(nome, f"CALCULATE ( [{base}], REMOVEFILTERS ( 'Países' ), 'Países'[iso3] = \"BRA\" )",
            "#,0.0" if "Motos" in nome else "#,0", P, f"{base} do Brasil no recorte, com qualquer filtro de país")
    add("Mediana de motos por mil (países)",
        "MEDIANX ( FILTER ( VALUES ( 'Países'[iso3] ), NOT ISBLANK ( [Motos por mil (país)] ) ), "
        "[Motos por mil (país)] )", "#,0.0", P, "Mediana das motos por mil habitantes entre os países do recorte")

    # ------------------------------------------------------------------ trajetórias (país × ano)
    T = "Trajetórias"
    for nome, coluna, fmt in [("Motos por mil (ano)", "motos_por_mil", "#,0.0"),
                              ("Carros por mil (ano)", "carros_por_mil", "#,0.0"),
                              ("PIB PPC (ano)", "pib_ppc", "#,0")]:
        add(nome, f"CALCULATE ( AVERAGE ( 'Países por ano'[{coluna}] ), 'Países por ano'[parcial] = FALSE () )",
            fmt, T, f"{coluna} no país e ano do contexto, sem o ano parcial")
    primeiro = ("CALCULATE ( {f} ( 'Países por ano'[Ano] ), 'Países por ano'[parcial] = FALSE (), "
                "NOT ISBLANK ( 'Países por ano'[motos_por_mil] ) )")
    add("Primeiro ano da trajetória", primeiro.format(f="MIN"), "0", T, "Primeiro ano com motos do país no filtro")
    add("Último ano da trajetória", primeiro.format(f="MAX"), "0", T, "Último ano completo com motos do país")
    add("Motos por mil no primeiro ano",
        "VAR _p = [Primeiro ano da trajetória]\nRETURN\n"
        "    CALCULATE ( [Motos por mil (ano)], 'Países por ano'[Ano] = _p )", "#,0.0", T,
        "Motos por mil no primeiro ano do país (um país por vez)")
    add("Motos por mil no último ano",
        "VAR _u = [Último ano da trajetória]\nRETURN\n"
        "    CALCULATE ( [Motos por mil (ano)], 'Países por ano'[Ano] = _u )", "#,0.0", T,
        "Motos por mil no último ano completo do país (um país por vez)")
    com_trajetoria = ("FILTER ( VALUES ( 'Países'[iso3] ), NOT ISBLANK ( [Motos por mil no primeiro ano] ) && "
                      "[Último ano da trajetória] > [Primeiro ano da trajetória] )")
    add("Países com trajetória", f"COUNTROWS ( {com_trajetoria} ) + 0", "#,0", T,
        "Países do filtro com pelo menos dois anos de motos")
    add("Países que perderam motos",
        f"COUNTROWS ( FILTER ( {com_trajetoria}, [Motos por mil no último ano] < [Motos por mil no primeiro ano] ) )"
        " + 0", "#,0", T, "Países do filtro com menos motos por mil no último ano que no primeiro")

    # ------------------------------------------------------------------ lugares: países e UFs (Moto ou carro)
    L = "Moto ou carro"
    uf_anos = ("VAR _a = [Ano da curva]\nVAR _anos = " + ANOS_RECORTE_MUN + "\n")
    add("Motos por mil (lugar)",
        uf_anos +
        "RETURN\n    SWITCH (\n        SELECTEDVALUE ( 'Lugares'[tipo] ),\n"
        "        \"País\", CALCULATE ( [Motos por mil (país)], TREATAS ( VALUES ( 'Lugares'[chave] ), "
        "'Países'[iso3] ) ),\n"
        "        \"UF\", CALCULATE (\n            DIVIDE ( SUM ( 'Municípios por ano'[motos] ), "
        "SUM ( 'Municípios por ano'[populacao] ) ) * 1000,\n"
        "            TREATAS ( VALUES ( 'Lugares'[chave] ), 'Municípios'[UF] ),\n            _anos\n        )\n    )",
        "#,0.0", L, "Motos por mil habitantes do país ou da UF no recorte (UF: soma dos municípios em dezembro)")
    add("Carros por mil (lugar)",
        uf_anos +
        "RETURN\n    SWITCH (\n        SELECTEDVALUE ( 'Lugares'[tipo] ),\n"
        "        \"País\", CALCULATE ( [Carros por mil (país)], TREATAS ( VALUES ( 'Lugares'[chave] ), "
        "'Países'[iso3] ) ),\n"
        "        \"UF\", CALCULATE (\n            DIVIDE ( SUM ( 'Municípios por ano'[carros] ), "
        "SUM ( 'Municípios por ano'[populacao] ) ) * 1000,\n"
        "            TREATAS ( VALUES ( 'Lugares'[chave] ), 'Municípios'[UF] ),\n            _anos\n        )\n    )",
        "#,0.0", L, "Carros (automóvel, camioneta e caminhonete) por mil habitantes do país ou da UF no recorte")
    add("Razão moto/carro", "DIVIDE ( [Motos por mil (lugar)], [Carros por mil (lugar)] )", "0.00", L,
        "Motos por carro no país ou na UF; acima de 1, mais motos que carros")
    pib_rs = "DIVIDE ( SUMX ( 'Municípios por ano', 'Municípios por ano'[pib_per_capita] * " \
             "'Municípios por ano'[populacao] ), SUM ( 'Municípios por ano'[populacao] ) )"
    add("PIB per capita da UF em R$", pib_rs, "#,0", L,
        "PIB per capita em reais correntes dos municípios do contexto (PIB somado ÷ população)", oculta=True)
    add("PIB PPC (lugar)",
        uf_anos +
        "VAR _uf =\n    AVERAGEX (\n        _anos,\n        VAR _ano = 'Municípios por ano'[Ano]\n"
        "        VAR _rel =\n            DIVIDE (\n"
        "                CALCULATE ( [PIB per capita da UF em R$], TREATAS ( VALUES ( 'Lugares'[chave] ), "
        "'Municípios'[UF] ) ),\n"
        "                CALCULATE ( [PIB per capita da UF em R$], REMOVEFILTERS ( 'Municípios' ) )\n            )\n"
        "        VAR _br =\n            CALCULATE (\n                AVERAGE ( 'Países por ano'[pib_ppc] ),\n"
        "                REMOVEFILTERS ( 'Países' ),\n                'Países por ano'[iso3] = \"BRA\",\n"
        "                'Países por ano'[Ano] = _ano\n            )\n"
        "        RETURN\n            IF ( NOT ISBLANK ( _rel ) && NOT ISBLANK ( _br ), _rel * _br )\n    )\n"
        "RETURN\n    SWITCH (\n        SELECTEDVALUE ( 'Lugares'[tipo] ),\n"
        "        \"País\", CALCULATE ( [PIB PPC (país)], TREATAS ( VALUES ( 'Lugares'[chave] ), 'Países'[iso3] ) ),\n"
        "        \"UF\", _uf\n    )",
        "#,0", L, "PIB per capita PPC do país; na UF, o PIB PPC do Brasil vezes a razão entre o PIB per capita da UF "
                  "e o do Brasil no mesmo ano (aproximação: mesma paridade de poder de compra no país inteiro)")
    no_eixo = ("FILTER ( VALUES ( 'Lugares'[chave] ), NOT ISBLANK ( [Razão moto/carro] ) && "
               "NOT ISBLANK ( [PIB PPC (lugar)] ) )")
    add("Lugares no gráfico", f"COUNTROWS ( {no_eixo} ) + 0", "#,0", L, "Países e UFs com razão e renda no recorte")
    for nome, tipo in [("Países com mais motos que carros", "País"), ("UFs com mais motos que carros", "UF")]:
        add(nome, f"COUNTROWS ( FILTER ( {no_eixo}, [Razão moto/carro] > 1 && "
                  f"CALCULATE ( SELECTEDVALUE ( 'Lugares'[tipo] ) ) = \"{tipo}\" ) ) + 0",
            "#,0", L, f"{tipo}s do gráfico com mais motos que carros")
    for nome, tipo in [("Países no gráfico", "País"), ("UFs no gráfico", "UF")]:
        add(nome, f"COUNTROWS ( FILTER ( {no_eixo}, CALCULATE ( SELECTEDVALUE ( 'Lugares'[tipo] ) ) = \"{tipo}\" ) )"
                  " + 0", "#,0", L, f"{tipo}s com razão e renda no recorte")
    add("Razão moto/carro do Brasil",
        "CALCULATE ( [Razão moto/carro], REMOVEFILTERS ( 'Lugares' ), 'Lugares'[chave] = \"BRA\" )", "0.00", L,
        "Motos por carro do Brasil no recorte")
    add("Lugar com a maior razão",
        f"VAR _t = TOPN ( 1, {no_eixo}, [Razão moto/carro], DESC )\nRETURN\n"
        "    CALCULATE ( SELECTEDVALUE ( 'Lugares'[Lugar] ), _t )", None, L,
        "País ou UF com mais motos por carro no recorte")
    add("Maior razão moto/carro", f"MAXX ( {no_eixo}, [Razão moto/carro] )", "0.00", L,
        "Maior razão moto/carro entre os lugares do gráfico")

    # ------------------------------------------------------------------ municípios (ano do filtro)
    B = "Municípios"
    def no_ano(expr):
        """Mede no ano do filtro; sem um ano só (nenhum ou vários), no último ano com PIB."""
        return f"VAR _a = [Ano dos municípios]\nRETURN\n    CALCULATE ( {expr}, 'Municípios por ano'[Ano] = _a )"

    add("Participação das motos",
        no_ano("DIVIDE ( SUM ( 'Municípios por ano'[motos] ), SUM ( 'Municípios por ano'[total] ) )"),
        "0.0%", B, "Motos (motocicleta + motoneta) ÷ frota total, em dezembro do ano do filtro")
    add("PIB per capita municipal", no_ano(pib_rs), "#,0", B,
        "PIB municipal corrente ÷ população, em R$ (vários municípios: PIB somado ÷ população somada)")
    add("Motos por mil hab. (municípios)",
        no_ano("DIVIDE ( SUM ( 'Municípios por ano'[motos] ), SUM ( 'Municípios por ano'[populacao] ) ) * 1000"),
        "#,0.0", B, "Motos por mil habitantes nos municípios do contexto")
    add("População (municípios)", no_ano("SUM ( 'Municípios por ano'[populacao] )"), "#,0", B, "População do IBGE")
    add("Motos (municípios)", no_ano("SUM ( 'Municípios por ano'[motos] )"), "#,0", B,
        "Motos em dezembro do ano do filtro")
    add("Ano dos municípios",
        "VAR _s = SELECTEDVALUE ( 'Municípios por ano'[Ano] )\nRETURN\n    IF (\n        ISBLANK ( _s ),\n"
        "        CALCULATE (\n            MAX ( 'Municípios por ano'[Ano] ),\n"
        "            REMOVEFILTERS ( 'Municípios por ano'[Ano] ),\n"
        "            NOT ISBLANK ( 'Municípios por ano'[pib_per_capita] )\n        ),\n        _s\n    )",
        "0", B, "Ano escolhido no filtro; sem um ano só, o último com PIB municipal")
    com_dado = "FILTER ( VALUES ( 'Municípios'[codigo_ibge] ), NOT ISBLANK ( [Participação das motos] ) )"
    com_pib = ("FILTER ( VALUES ( 'Municípios'[codigo_ibge] ), NOT ISBLANK ( [Participação das motos] ) && "
               "NOT ISBLANK ( [PIB per capita municipal] ) )")
    add("Municípios no mapa", f"COUNTROWS ( {com_dado} ) + 0", "#,0", B, "Municípios com frota no ano e no filtro")
    add("Municípios com PIB", f"COUNTROWS ( {com_pib} ) + 0", "#,0", B,
        "Municípios com frota e PIB per capita no ano e no filtro (o PIB municipal vai até 2023)")
    for nome, q in [("PIB per capita no limite do quinto mais pobre", 0.2),
                    ("PIB per capita no limite do quinto mais rico", 0.8)]:
        add(nome, f"PERCENTILEX.INC ( {com_pib}, [PIB per capita municipal], {q} )", "#,0", B,
            f"Percentil {int(q * 100)} do PIB per capita entre os municípios do filtro")
    add("Participação mediana no quinto mais pobre",
        "VAR _l = [PIB per capita no limite do quinto mais pobre]\nRETURN\n"
        f"    MEDIANX ( FILTER ( {com_pib}, [PIB per capita municipal] <= _l ), [Participação das motos] )",
        "0.0%", B, "Mediana da participação das motos nos 20 % de municípios de menor PIB per capita do filtro")
    add("Participação mediana no quinto mais rico",
        "VAR _l = [PIB per capita no limite do quinto mais rico]\nRETURN\n"
        f"    MEDIANX ( FILTER ( {com_pib}, [PIB per capita municipal] >= _l ), [Participação das motos] )",
        "0.0%", B, "Mediana da participação das motos nos 20 % de municípios de maior PIB per capita do filtro")
    add("Participação mediana dos municípios", f"MEDIANX ( {com_dado}, [Participação das motos] )", "0.0%", B,
        "Mediana da participação das motos entre os municípios do filtro")
    add("Correlação de postos no filtro",
        f"VAR _t = ADDCOLUMNS ( {com_pib}, \"@x\", [PIB per capita municipal], \"@y\", [Participação das motos] )\n"
        "VAR _r =\n    ADDCOLUMNS (\n        _t,\n        \"@rx\", RANKX ( _t, [@x],, ASC ),\n"
        "        \"@ry\", RANKX ( _t, [@y],, ASC )\n    )\n"
        "VAR _n = COUNTROWS ( _r )\n"
        "VAR _mx = AVERAGEX ( _r, [@rx] )\nVAR _my = AVERAGEX ( _r, [@ry] )\n"
        "VAR _sxy = SUMX ( _r, ( [@rx] - _mx ) * ( [@ry] - _my ) )\n"
        "VAR _sxx = SUMX ( _r, ( [@rx] - _mx ) ^ 2 )\nVAR _syy = SUMX ( _r, ( [@ry] - _my ) ^ 2 )\n"
        "RETURN\n    IF ( _n >= 10, DIVIDE ( _sxy, SQRT ( _sxx * _syy ) ) )",
        "+0.00;-0.00;0.00", B, "Spearman entre participação das motos e PIB per capita nos municípios do filtro "
                               "(empates com o mesmo posto, sem a média dos postos)")

    # ------------------------------------------------------------------ Recife em foco (mês)
    R = "Recife em foco"
    add("Município em foco", "SELECTEDVALUE ( 'Municípios'[Município (UF)], \"vários municípios\" )", None, R,
        "Município escolhido no filtro da página")
    add("UF em foco", "SELECTEDVALUE ( 'Municípios'[UF] )", None, R, "UF do município escolhido")
    add("Primeiro mês", "CALCULATE ( MIN ( 'Meses'[Mês] ), REMOVEFILTERS ( 'Meses' ) )", "mmm/yyyy", R,
        "Primeiro mês da série (jan/2013)")
    add("Último mês", "CALCULATE ( MAX ( 'Meses'[Mês] ), REMOVEFILTERS ( 'Meses' ) )", "mmm/yyyy", R,
        "Último mês publicado pela Senatran")
    for veic, col in VEICULOS:
        for geo, filtro in GEOS:
            base = f"{veic} {geo}"
            soma = f"SUM ( 'Frota mensal'[{col}] )"
            if filtro is None:
                expr = soma
            elif "_uf" in filtro:
                expr = f"VAR _uf = [UF em foco]\nRETURN\n    CALCULATE (\n        {soma},\n        {filtro}\n    )"
            else:
                expr = f"CALCULATE ( {soma}, {filtro} )"
            add(base, expr, "#,0", R, f"{veic} {geo} no mês do contexto (Senatran)")
            add(f"{base} no primeiro mês", f"VAR _m = [Primeiro mês]\nRETURN\n    CALCULATE ( [{base}], "
                                           "'Meses'[Mês] = _m )", "#,0", R, f"{veic} {geo} em jan/2013")
            add(f"{base} no último mês", f"VAR _m = [Último mês]\nRETURN\n    CALCULATE ( [{base}], "
                                         "'Meses'[Mês] = _m )", "#,0", R, f"{veic} {geo} no último mês publicado")
            if col in ("motos", "automoveis"):
                add(f"Índice de {veic.lower()} {geo}", f"DIVIDE ( [{base}], [{base} no primeiro mês] ) * 100",
                    "#,0.0", R, f"{veic} {geo} no mês, com jan/2013 = 100")
                add(f"Crescimento de {veic.lower()} {geo}",
                    f"DIVIDE ( [{base} no último mês], [{base} no primeiro mês] ) - 1", "+0%;-0%;0%", R,
                    f"Variação de {veic.lower()} {geo} de jan/2013 ao último mês")
    for geo, _ in GEOS:
        add(f"Participação das motos {geo}", f"DIVIDE ( [Motos {geo}], [Frota {geo}] )", "0.0%", R,
            f"Motos ÷ frota total {geo} no mês do contexto")
        add(f"Participação das motos {geo} no último mês",
            f"DIVIDE ( [Motos {geo} no último mês], [Frota {geo} no último mês] )", "0.0%", R,
            f"Motos ÷ frota total {geo} no último mês")
        add(f"Participação das motos {geo} no primeiro mês",
            f"DIVIDE ( [Motos {geo} no primeiro mês], [Frota {geo} no primeiro mês] )", "0.0%", R,
            f"Motos ÷ frota total {geo} em jan/2013")
    add("Motos por automóvel no município no último mês",
        "DIVIDE ( [Motos no município no último mês], [Automóveis no município no último mês] )", "0.00", R,
        "Motos por automóvel no município, no último mês")

    # ------------------------------------------------------------------ testes do pré-registro
    S = "Testes"
    for teste_gold, codigo, _, _ in TESTES:
        for rot, col, fmt in CAMPOS_TESTE:
            add(f"{rot} do {codigo}",
                f"CALCULATE ( MAX ( 'Testes'[{col}] ), REMOVEFILTERS ( 'Testes' ), REMOVEFILTERS ( 'Rótulos dos testes' ),"
                f" 'Testes'[teste] = {dax_txt(teste_gold)} )",
                fmt, S, f"{rot} do teste {codigo} do pré-registro (fixo, não muda com filtros)")
    add("Intercepto do H1",
        "VAR _b = [Estimativa do H1]\nRETURN\n"
        "    AVERAGEX ( 'Curva do H1', LN ( MAX ( 'Curva do H1'[motos_prevista], 0.000001 ) ) - _b * "
        "LN ( MAX ( 'Curva do H1'[pib_ppc], 0.000001 ) ) )", "0.000", S,
        "a da reta do H1, ln(motos) = a + b ln(PIB PPC), tirado dos pontos da curva ajustada")
    # no grão do teste (florestas e tabela)
    for rot, col, fmt in CAMPOS_TESTE:
        add(f"{rot} do teste", f"MAX ( 'Testes'[{col}] )", fmt, S, f"{rot} do teste no contexto")
    add("Estatística do teste", "SELECTEDVALUE ( 'Testes'[estatistica] )", None, S, "b ou rho")
    add("Grupo do teste",
        "SWITCH ( SELECTEDVALUE ( 'Testes'[rotulo] ), \"principal\", \"Principal\", \"robustez\", \"Robustez\", "
        "\"Exploratório\" )", None, S, "Principal, robustez ou exploratório")
    add("Hipótese do teste", "SELECTEDVALUE ( 'Testes'[hipotese] )", None, S, "H1 ou H2")
    add("Resultado do teste",
        "VAR _c = SELECTEDVALUE ( 'Testes'[confirma] )\nVAR _r = SELECTEDVALUE ( 'Testes'[rotulo] )\nRETURN\n"
        "    IF ( _r = \"exploratório\", \"exploratório, sem sinal esperado\",\n"
        "        IF ( _c, \"confirma o sinal esperado\", \"não confirma\" ) )", None, S,
        "Se o teste confirma o sinal esperado no pré-registro")
    return M
