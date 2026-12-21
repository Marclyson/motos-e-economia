"""Medidas HTML (visual HTML Content) e folhas de estilo do painel: logotipo, linha de contexto, placares,
páginas de dica e os textos da página Como ler.

Todo número que vem dos dados é medida no contexto atual (FORMAT dentro do DAX), nunca número escrito no texto.
"""

import base64
from pathlib import Path

from modelo import dax_txt, medida

LOGO = Path(__file__).resolve().parent / "tema" / "dome-logo-branco.png"  # derivado de domeanalytics/Logo

CSS_BASE = ("*{font-family:'Segoe UI','Open Sans',sans-serif;box-sizing:border-box}html,body{margin:0;overflow:hidden}"
            ".vazio{font-size:12px;color:#8A8886}")
CSS_CTX = CSS_BASE + (".ctx{font-size:11px;color:#C8C6C4;line-height:1.45}.ctx b{color:#FFFFFF;font-weight:600}"
                      ".ctx span{margin:0 6px;color:#605E5C}")
CSS_PLACAR = CSS_BASE + """.pl{display:flex;align-items:stretch;height:82px;gap:8px}
.k{flex:1;min-width:0;background:#252423;border-top:3px solid #3C3C41;padding:5px 8px;overflow:hidden}
.k.dest{border-top-color:#F2C811}
.r{font-size:9px;letter-spacing:.04em;text-transform:uppercase;color:#C8C6C4;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.v{font-size:22px;font-weight:600;color:#FFFFFF;line-height:1.1;margin-top:1px;white-space:nowrap;font-variant-numeric:tabular-nums}
.k.dest .v{color:#F2C811}
.s{font-size:10px;color:#A19F9D;margin-top:2px;line-height:1.2}"""
CSS_LOGO = CSS_BASE + ".logo{display:flex;justify-content:center}.logo img{width:52px;height:auto}"
CSS_TEXTO = CSS_BASE + """
.tit{font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:#967100;font-weight:700;margin:8px 0 3px 0}
.tit:first-child{margin-top:0}
p,li{font-size:12px;line-height:1.45;color:#323130;margin:0 0 6px 0}
ul{margin:0 0 4px 0;padding-left:16px}b{color:#191919}
a{color:#191919;text-decoration:underline;text-decoration-color:#F2C811}
table{border-collapse:collapse;width:100%}
th{font-size:9px;letter-spacing:.06em;text-transform:uppercase;color:#8A8886;text-align:left;font-weight:600;border-bottom:1px solid #E1DFDD;padding:3px 6px}
td{font-size:11px;color:#323130;border-bottom:1px solid #EDEBE9;padding:3px 6px;vertical-align:top}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
tr.pr td{font-weight:700;color:#191919}
.ex td,.ex th{padding:2px 6px;white-space:nowrap}.ex td{font-size:11px;line-height:1.25}.ex td:first-child{white-space:normal}
.cols{column-count:2;column-gap:28px;column-fill:auto;height:calc(100vh - 2px)}.cols .tit{break-after:avoid}.cols p{break-inside:avoid-column}
.aviso{border-left:3px solid #F2C811;background:#FBF8EC;padding:6px 10px;font-size:11px;color:#323130;margin-top:8px;line-height:1.4}"""
CSS_LER = CSS_TEXTO + """
p,li{font-size:11px;line-height:1.4;margin:0 0 5px 0}.tit{margin:6px 0 2px 0}.tit:first-child{margin-top:0}
.ex td,.ex th{padding:1px 5px}.ex td{font-size:10.5px;line-height:1.3}
.cols{column-gap:20px}"""
CSS_DICA = CSS_BASE + """html,body{background:#191919;height:100%}
.tt{background:#191919;color:#FFFFFF;padding:11px 14px;border-top:3px solid #F2C811;min-height:100%}
.kk{font-size:9px;letter-spacing:.08em;text-transform:uppercase;color:#F2C811;font-weight:700}
.t{font-size:15px;font-weight:600;margin:2px 0 6px}
table{border-collapse:collapse;width:100%}
td{font-size:11px;color:#E1DFDD;padding:3px 4px;border-bottom:1px solid #2D2D30;white-space:nowrap}
td.n{text-align:right;font-variant-numeric:tabular-nums;color:#FFFFFF;font-weight:600}
.f{font-size:9px;color:#A19F9D;border-top:1px solid #3C3C41;padding-top:5px;margin-top:6px;line-height:1.35;white-space:normal}"""


def kpi(rotulo: str, valor_dax: str, sub_dax: str, destaque=False) -> str:
    cls = "k dest" if destaque else "k"
    return (f"\"<div class='{cls}'><div class='r'>{rotulo}</div><div class='v'>\" & {valor_dax} & "
            f"\"</div><div class='s'>\" & {sub_dax} & \"</div></div>\"")


def placar(variaveis: str, kpis: list[str]) -> str:
    """variaveis: linhas VAR do DAX (ou vazio); kpis: saídas de kpi()."""
    corpo = " & ".join(kpis)
    var = variaveis.strip() + "\n" if variaveis.strip() else ""
    return f"{var}RETURN\n    \"<div class='pl'>\" & {corpo} & \"</div>\"" if var else \
        f"\"<div class='pl'>\" & {corpo} & \"</div>\""


def fmt(x, f, vazio="sem dado"):
    """FORMAT com texto no lugar do vazio."""
    return f'IF ( ISBLANK ( {x} ), "{vazio}", FORMAT ( {x}, "{f}" ) )'


def ic(codigo: str, f="+0.00;-0.00;0.00") -> str:
    return (f'"IC 95 %: " & FORMAT ( [IC inferior do {codigo}], "{f}" ) & " a " & '
            f'FORMAT ( [IC superior do {codigo}], "{f}" )')


def p_txt(codigo: str) -> str:
    return f'IF ( [p do {codigo}] < 0.001, "p < 0,001", "p = " & FORMAT ( [p do {codigo}], "0.00" ) )'


def linha_dica(rotulo: str, valor: str) -> str:
    return f"\"<tr><td>{rotulo}</td><td class='n'>\" & {valor} & \"</td></tr>\""


def medidas_html() -> list[str]:
    M = []

    def add(nome, expr, desc, pasta="Visual", oculta=True):
        M.append(medida(nome, expr, None, pasta, desc, oculta))

    logo = "data:image/png;base64," + base64.b64encode(LOGO.read_bytes()).decode("ascii")
    add("html Logo", dax_txt(f"<div class='logo'><img src='{logo}' alt='Dome Analytics'></div>"),
        "Logotipo da Dome Analytics no topo do trilho")

    sep = '"<span>·</span>"'

    def ctx(*partes):
        return "\"<div class='ctx'>\" & " + f" & {sep} & ".join(partes) + " & \"</div>\""

    destaque = ('IF ( ISFILTERED ( \'Países\'[Destaque] ) && HASONEVALUE ( \'Países\'[Destaque] ), '
                'LOWER ( SELECTEDVALUE ( \'Países\'[Destaque] ) ), "todos os países do ITF/OCDE" )')
    add("html Contexto curva", ctx('"<b>" & [Recorte da curva (texto)] & "</b>"',
                                   'FORMAT ( [Países na curva], "#,0" ) & " países na curva"', destaque),
        "Linha de contexto da página A curva")
    add("html Contexto trajetórias", ctx('"<b>" & FORMAT ( [Países com trajetória], "#,0" ) & " países escolhidos</b>"',
                                         '"motos por mil habitantes, 1994 a 2025"', '"ano parcial de 2026 fora"'),
        "Linha de contexto da página Trajetórias")
    add("html Contexto razão", ctx('"<b>" & [Recorte da curva (texto)] & "</b>"',
                                   'FORMAT ( [Países no gráfico], "#,0" ) & " países e " & '
                                   'FORMAT ( [UFs no gráfico], "#,0" ) & " UFs"', '"renda em PPC nos dois"'),
        "Linha de contexto da página Moto ou carro")
    regiao = ('IF ( ISFILTERED ( \'Municípios\'[Região] ) || ISFILTERED ( \'Municípios\'[UF] ), '
              '"filtro de região ou UF", "Brasil inteiro" )')
    add("html Contexto municípios", ctx('"<b>Dezembro de " & FORMAT ( [Ano dos municípios], "0" ) & "</b>"',
                                        'FORMAT ( [Municípios no mapa], "#,0" ) & " municípios"', regiao),
        "Linha de contexto da página Brasil por município")
    add("html Contexto recife", ctx('"<b>" & [Município em foco] & "</b>"',
                                    '"Senatran, jan/2013 a " & FORMAT ( [Último mês], "mmm/yyyy" )',
                                    '"ciclomotor fora da soma de motos"'),
        "Linha de contexto da página Recife em foco")

    add("html Placar curva", placar("", [
        kpi("Inclinação do H1", 'FORMAT ( [Estimativa do H1], "+0.00;-0.00;0.00" )',
            ic("H1") + ' & " · " & ' + p_txt("H1"), destaque=True),
        kpi("Países na curva", 'FORMAT ( [Países na curva], "#,0" )', "[Recorte da curva (texto)]"),
        kpi("Inclinação no recorte", fmt("[Inclinação no recorte]", "+0.00;-0.00;0.00"),
            '"r = " & ' + fmt("[Correlação no recorte]", "+0.00;-0.00;0.00") + ' & ", sem intervalo"'),
        kpi("Brasil", fmt("[Motos por mil do Brasil]", "#,0"),
            '"motos por mil hab. · PIB PPC US$ " & ' + fmt("[PIB PPC do Brasil]", "#,0"))]),
        "Placar da página A curva")
    add("html Placar trajetórias", placar("", [
        kpi("Dentro de cada país", 'FORMAT ( [Estimativa do H1_painel], "+0.00;-0.00;0.00" )',
            ic("H1_painel") + ' & " · " & ' + p_txt("H1_painel"), destaque=True),
        kpi("Países escolhidos", 'FORMAT ( [Países com trajetória], "#,0" )', '"com dois anos ou mais de dados"'),
        kpi("Perderam motos", 'FORMAT ( [Países que perderam motos], "#,0" )',
            '"do primeiro ao último ano de cada um"'),
        kpi("Brasil, último ano",
            fmt("CALCULATE ( [Motos por mil no último ano], REMOVEFILTERS ( 'Países' ), 'Países'[iso3] = \"BRA\" )",
                "#,0"),
            '"motos por mil hab. em " & FORMAT ( CALCULATE ( [Último ano da trajetória], REMOVEFILTERS ( \'Países\' ), '
            '\'Países\'[iso3] = "BRA" ), "0" )')]),
        "Placar da página Trajetórias")
    add("html Placar razão", placar("", [
        kpi("Razão × renda", 'FORMAT ( [Estimativa do H1_razao], "+0.00;-0.00;0.00" )',
            ic("H1_razao") + ' & " · " & ' + p_txt("H1_razao"), destaque=True),
        kpi("Mais motos que carros", 'FORMAT ( [Países com mais motos que carros], "#,0" ) & " + " & '
                                     'FORMAT ( [UFs com mais motos que carros], "#,0" )', '"países + UFs do gráfico"'),
        kpi("Brasil", fmt("[Razão moto/carro do Brasil]", "0.00"), '"motos por carro"'),
        kpi("Maior razão", fmt("[Maior razão moto/carro]", "0.00"), "[Lugar com a maior razão]")]),
        "Placar da página Moto ou carro")
    add("html Placar municípios", placar("", [
        kpi("H2: Spearman em 2022", 'FORMAT ( [Estimativa do H2], "+0.00;-0.00;0.00" )',
            ic("H2") + ' & " · " & FORMAT ( [n do H2], "#,0" ) & " municípios"', destaque=True),
        kpi("Quinto mais pobre", fmt("[Participação mediana no quinto mais pobre]", "0.0 %"),
            '"participação mediana das motos"'),
        kpi("Quinto mais rico", fmt("[Participação mediana no quinto mais rico]", "0.0 %"),
            '"participação mediana das motos"'),
        kpi("Spearman no filtro", fmt("[Correlação de postos no filtro]", "+0.00;-0.00;0.00"),
            'FORMAT ( [Municípios com PIB], "#,0" ) & " municípios com PIB"')]),
        "Placar da página Brasil por município")
    add("html Placar recife", placar("", [
        kpi("Motos", fmt("[Motos no município no último mês]", "#,0"),
            fmt("[Crescimento de motos no município]", "+0 %;-0 %;0 %") + ' & " desde jan/2013"', destaque=True),
        kpi("Automóveis", fmt("[Automóveis no município no último mês]", "#,0"),
            fmt("[Crescimento de automóveis no município]", "+0 %;-0 %;0 %") + ' & " desde jan/2013"'),
        kpi("Motos na frota", fmt("[Participação das motos no município no último mês]", "0.0 %"),
            '"eram " & ' + fmt("[Participação das motos no município no primeiro mês]", "0.0 %")
            + ' & " em jan/2013"'),
        kpi("Motos na UF", fmt("[Crescimento de motos na UF]", "+0 %;-0 %;0 %"),
            '"no Brasil, " & ' + fmt("[Crescimento de motos no Brasil]", "+0 %;-0 %;0 %")
            + ' & " desde jan/2013"')]),
        "Placar da página Recife em foco")

    # ------------------------------------------------------------------ páginas de dica
    ano_ponto = "HASONEVALUE ( 'Países por ano'[Ano] ) && ISFILTERED ( 'Países por ano'[Ano] )"
    add("html Dica país", f"""VAR _pais = SELECTEDVALUE ( 'Países'[País] )
VAR _ano = {ano_ponto}
VAR _ac = [Ano da curva]
VAR _rec = IF ( _ano, "Ano " & SELECTEDVALUE ( 'Países por ano'[Ano] ), [Recorte da curva (texto)] )
VAR _m = IF ( _ano, [Motos por mil (ano)], [Motos por mil (país)] )
VAR _c = IF ( _ano, [Carros por mil (ano)], [Carros por mil (país)] )
VAR _p = IF ( _ano, [PIB PPC (ano)], [PIB PPC (país)] )
VAR _f = IF ( _ano, SELECTEDVALUE ( 'Países por ano'[Fonte da frota] ),
    IF ( _ac = 0, "média dos anos de 2015 a 2019",
        CALCULATE ( SELECTEDVALUE ( 'Países por ano'[Fonte da frota] ), 'Países por ano'[Ano] = _ac ) ) )
RETURN
    IF (
        ISBLANK ( _pais ),
        "<div class='tt'><div class='vazio'>Passe o mouse sobre um país.</div></div>",
        "<div class='tt'><div class='kk'>" & _rec & "</div><div class='t'>" & _pais & "</div><table>"
            & {linha_dica("Motos por mil hab.", fmt("_m", "#,0.0"))}
            & {linha_dica("Carros por mil hab.", fmt("_c", "#,0.0"))}
            & {linha_dica("Motos por carro", fmt("DIVIDE ( _m, _c )", "0.00"))}
            & {linha_dica("PIB per capita PPC (US$)", fmt("_p", "#,0"))}
            & "</table><div class='f'>Grupo: " & LOWER ( SELECTEDVALUE ( 'Países'[Grupo de renda] ) )
            & ". Frota: " & COALESCE ( _f, "ITF/OCDE" ) & ". Renda: Banco Mundial, PPC em dólar de 2021.</div></div>"
    )""", "Página de dica: os números do país sob o mouse")
    add("html Dica município", f"""VAR _mun = SELECTEDVALUE ( 'Municípios'[Município (UF)] )
RETURN
    IF (
        ISBLANK ( _mun ),
        "<div class='tt'><div class='vazio'>Passe o mouse sobre um município.</div></div>",
        "<div class='tt'><div class='kk'>Dezembro de " & FORMAT ( [Ano dos municípios], "0" ) & " · "
            & SELECTEDVALUE ( 'Municípios'[Região] ) & "</div><div class='t'>" & _mun & "</div><table>"
            & {linha_dica("Motos na frota", fmt("[Participação das motos]", "0.0 %"))}
            & {linha_dica("Motos", fmt("[Motos (municípios)]", "#,0"))}
            & {linha_dica("Motos por mil hab.", fmt("[Motos por mil hab. (municípios)]", "#,0.0"))}
            & {linha_dica("PIB per capita (R$)", fmt("[PIB per capita municipal]", "#,0", "só até 2023"))}
            & {linha_dica("População", fmt("[População (municípios)]", "#,0"))}
            & "</table><div class='f'>Motos = motocicleta + motoneta (Senatran). PIB per capita: PIB municipal "
            & "corrente do IBGE ÷ população.</div></div>"
    )""", "Página de dica: os números do município sob o mouse")

    # ------------------------------------------------------------------ página Recife: tabela de comparação
    def linha_geo(rot, geo):
        return (f"\"<tr><td><b>\" & {rot} & \"</b></td><td class='n'>\" & "
                f"{fmt(f'[Motos {geo} no primeiro mês]', '#,0')} & \"</td><td class='n'>\" & "
                f"{fmt(f'[Motos {geo} no último mês]', '#,0')} & \"</td><td class='n'>\" & "
                f"{fmt(f'[Crescimento de motos {geo}]', '+0 %;-0 %;0 %')} & \"</td><td class='n'>\" & "
                f"{fmt(f'[Crescimento de automóveis {geo}]', '+0 %;-0 %;0 %')} & \"</td><td class='n'>\" & "
                f"{fmt(f'[Participação das motos {geo} no último mês]', '0.0 %')} & \"</td></tr>\"")
    add("html Comparação recife", f"""VAR _ult = FORMAT ( [Último mês], "mmm/yyyy" )
RETURN
    "<table class='ex'><tr><th></th><th class='n'>Motos jan/2013</th><th class='n'>Motos " & _ult
        & "</th><th class='n'>Motos</th><th class='n'>Automóveis</th><th class='n'>Motos na frota</th></tr>"
        & {linha_geo("[Município em foco]", "no município")}
        & {linha_geo('"UF (" & [UF em foco] & ")"', "na UF")}
        & {linha_geo('"Brasil"', "no Brasil")}
        & "</table><p style='margin-top:6px;font-size:11px;color:#605E5C'>Motos e automóveis: variação de "
        & "jan/2013 a " & _ult & ". Motos na frota: participação em " & _ult & ".</p>\"""",
        "Tabela com o município, a UF e o Brasil: motos e automóveis de jan/2013 ao último mês")

    # ------------------------------------------------------------------ página Moto ou carro: ranking
    linha_rank = ("\"<tr><td>\" & 'Lugares'[Lugar] & \"</td><td class='n'>\" & FORMAT ( [Razão moto/carro], "
                  "\"0.00\" ) & \"</td><td class='n'>\" & FORMAT ( [Motos por mil (lugar)], \"#,0\" ) & "
                  "\"</td><td class='n'>\" & FORMAT ( [Carros por mil (lugar)], \"#,0\" ) & \"</td></tr>\"")
    add("html Ranking razão", f"""VAR _t =
    TOPN (
        8,
        FILTER ( VALUES ( 'Lugares'[Lugar] ), NOT ISBLANK ( [Razão moto/carro] ) && NOT ISBLANK ( [PIB PPC (lugar)] ) ),
        [Razão moto/carro], DESC
    )
RETURN
    "<table class='ex'><tr><th>Mais motos por carro</th><th class='n'>Razão</th><th class='n'>Motos/mil</th>"
        & "<th class='n'>Carros/mil</th></tr>"
        & CONCATENATEX ( _t, {linha_rank}, "", [Razão moto/carro], DESC ) & "</table>\"""",
        "Os oito lugares com mais motos por carro no recorte")

    # ------------------------------------------------------------------ página Como ler
    linha_teste = ("\"<tr\" & IF ( [Grupo do teste] = \"Principal\", \" class='pr'\", \"\" ) & \"><td>\" "
                   "& [Hipótese do teste] & \"</td><td>\" & 'Rótulos dos testes'[Teste] & \"</td><td>\" & "
                   "[Grupo do teste] & \"</td><td class='n'>\" & [Estatística do teste] & \" \" & "
                   "FORMAT ( [Estimativa do teste], \"+0.00;-0.00;0.00\" ) & \"</td><td class='n'>\" & "
                   "IF ( ISBLANK ( [IC inferior do teste] ), \"–\", FORMAT ( [IC inferior do teste], "
                   "\"+0.00;-0.00;0.00\" ) & \" a \" & FORMAT ( [IC superior do teste], \"+0.00;-0.00;0.00\" ) ) & "
                   "\"</td><td class='n'>\" & IF ( [p do teste] < 0.001, \"< 0,001\", FORMAT ( [p do teste], "
                   "\"0.00\" ) ) & \"</td><td class='n'>\" & FORMAT ( [n do teste], \"#,0\" ) & \"</td></tr>\"")
    add("html Tabela de testes", f"""VAR _linhas =
    CONCATENATEX (
        VALUES ( 'Rótulos dos testes'[Teste] ),
        {linha_teste},
        "",
        CALCULATE ( MAX ( 'Rótulos dos testes'[ordem_teste] ) ), ASC
    )
RETURN
    "<table class='ex'><tr><th></th><th>Teste</th><th>Grupo</th><th class='n'>Estimativa</th>"
        & "<th class='n'>IC 95 %</th><th class='n'>p</th><th class='n'>n</th></tr>" & _linhas & "</table>\"""",
        "Tabela com os 11 testes do pré-registro, como saíram")

    add("html Método", """
    "<div class='cols'><div class='tit'>A pergunta</div><p>A frota de motos acompanha a renda? O estudo compara "
        & "países (ITF/OCDE e Banco Mundial) e municípios (Senatran e IBGE), com testes escritos num pré-registro "
        & "antes de cruzar frota e renda.</p>"
        & "<div class='tit'>Definições</div><p><b>Motos</b>: motocicleta + motoneta (Senatran); duas rodas (ITF). "
        & "Ciclomotor fica à parte. <b>Carros</b>: automóvel + camioneta + caminhonete. <b>Frota do ano</b>: a de "
        & "dezembro. <b>Renda</b>: PIB per capita PPC de 2021 (países) e PIB municipal ÷ população.</p>"
        & "<div class='tit'>H1, países</div><p>ln(motos por mil) em ln(PIB PPC), média de 2015 a 2019, "
        & FORMAT ( [n do H1], "#,0" ) & " países, erro HC3. Sinal esperado: negativo.</p>"
        & "<div class='tit'>H2, municípios</div><p>Spearman entre a fatia das motos e o PIB per capita em 2022, "
        & FORMAT ( [n do H2], "#,0" ) & " municípios, bootstrap de 10.000 reamostras. Sinal esperado: "
        & "negativo.</p></div>\"""",
        "Texto da página Como ler: pergunta, definições e testes")
    add("html Limites", """
    "<div class='tit'>Associação, não causa</div><p>Os testes medem se motos e renda andam juntas. Não dizem que "
        & "a renda causa a moto, nem o contrário: clima, relevo, crédito, transporte público e trabalho por "
        & "aplicativo mexem nas duas coisas.</p>"
        & "<div class='tit'>Faixa de renda</div><p>O ITF quase não tem países abaixo de US$ 15 mil PPC: a curva "
        & "mundial fala do lado de renda média alta e alta. Microestados ficam fora do H1.</p>"
        & "<div class='tit'>Brasil e UFs</div><p>O Brasil usa a Senatran desde 2013 (em 2014, "
        & FORMAT ( [Motos por mil do Brasil na Senatran em 2014], "#,0.0" ) & " motos por mil, contra "
        & FORMAT ( [Motos por mil do Brasil no ITF em 2014], "#,0.0" ) & " do ITF). A renda das UFs em PPC é "
        & "aproximada: o PIB PPC do Brasil vezes a razão entre o PIB per capita da UF e o do Brasil.</p>"
        & "<div class='tit'>Recife</div><p>Sem marcos de calendário: nenhuma data, como a chegada dos aplicativos, "
        & "foi conferida em fonte primária. O painel não atribui a nenhuma delas a virada da frota.</p>\"""",
        "Limites do estudo: associação, faixa de renda, Brasil e UFs, Recife")
    url = "SUBSTITUTE ( SUBSTITUTE ( 'Fontes'[URL], \"https://\", \"\" ), \"www.\", \"\" )"
    host = f"LEFT ( {url}, SEARCH ( \"/\", {url} & \"/\" ) - 1 )"
    linha_fonte = ("\"<p><b>\" & 'Fontes'[Fonte] & \"</b>: \" & 'Fontes'[Conjunto] & \" (\" & "
                   "'Fontes'[Licença] & \"). <a href='\" & 'Fontes'[URL] & \"'>\" & " + host + " & \"</a></p>\"")
    add("html Fontes", f"""
    "<div class='tit'>Fontes e licenças</div>"
        & CONCATENATEX ( 'Fontes', {linha_fonte}, "", 'Fontes'[Fonte], ASC )
        & "<p>Mapa: centroides das malhas do IBGE.</p>\"""",
        "Fontes, licenças e a referência ao ITF/OCDE")
    return M


def medidas_apoio_html() -> list[str]:
    """Números do Brasil nas duas fontes, usados no texto de limites."""
    out = []
    for fonte, nome in (("Senatran", "Motos por mil do Brasil na Senatran em 2014"),
                        ("ITF", "Motos por mil do Brasil no ITF em 2014")):
        out.append(medida(nome, f"CALCULATE ( MAX ( 'Brasil nas duas fontes'[motos_por_mil] ), REMOVEFILTERS (), "
                                f"'Brasil nas duas fontes'[ano] = 2014, 'Brasil nas duas fontes'[fonte_frota] = "
                                f"\"{fonte}\" )", "#,0.0", "Países", f"Brasil em dez/2014 pela {fonte}"))
    return out

