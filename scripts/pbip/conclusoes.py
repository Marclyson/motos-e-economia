"""Blocos "O que isso quer dizer": a interpretação de cada página, montada por medida DAX no contexto atual.

As regras de decisão ficam aqui duas vezes: em Python (regra_*), que os testes exercitam ramo a ramo, e no DAX
gerado a partir das mesmas constantes. Os textos seguem a regra do tour: todo número que vem dos dados entra
como {Medida:formato} (ver tour_medidas.texto_dax), inclusive o veredito de cada teste.
"""

from modelo import medida
from tour_medidas import texto_dax

FORCA = ((0.1, "desprezível"), (0.3, "fraca"), (0.5, "moderada"))  # acima de 0,5: forte
MIN_PAISES = 10  # abaixo disso, o recorte de países é pequeno para descrever uma inclinação
MIN_MUNICIPIOS = 30
PASTA = "Conclusões"

ESTUDO = "Resultado do estudo, pré-registrado"
EXPLORATORIO = "Exploratório: levanta pergunta, não conclui"
FILTRO = "No filtro atual"

CSS_CONCLUSAO = """*{font-family:'Segoe UI','Open Sans',sans-serif;box-sizing:border-box}
html,body{margin:0;overflow:hidden;background:#FFFFFF}
.cc{border-top:3px solid #F2C811;padding:10px 14px 8px}
.k{font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:#967100;font-weight:700;margin-bottom:6px}
.r{font-size:9px;letter-spacing:.06em;text-transform:uppercase;color:#8A8886;font-weight:700;margin:8px 0 2px}
.r:first-of-type{margin-top:0}
p{font-size:12px;line-height:1.45;color:#323130;margin:0 0 4px}
b{color:#191919;font-weight:700}"""


# ------------------------------------------------------------------ regras (espelho do DAX)

def forca(r) -> str:
    a = abs(r)
    for limite, nome in FORCA:
        if a < limite:
            return nome
    return "forte"


def regra_teste(confirma, ic_inf, ic_sup) -> str:
    """Veredito de um teste pré-registrado: confirma, ou não confirma com o intervalo cruzando o zero ou com o
    sinal contrário ao esperado."""
    if confirma:
        return "confirma"
    if ic_inf is not None and ic_sup is not None and ic_inf <= 0 <= ic_sup:
        return "nulo"
    return "contrario"


def regra_recorte(n, b) -> str:
    """Página A curva: descrição da inclinação dos países do recorte."""
    if b is None or n < MIN_PAISES:
        return "pequeno"
    return "sobe" if b > 0 else "desce"


def regra_trajetorias(paises, perderam) -> str:
    if paises == 0:
        return "vazio"
    if perderam == 0:
        return "nenhum"
    if perderam == paises:
        return "todos"
    return "parte"


def regra_razao(lugares, ufs, brasil) -> str:
    if lugares == 0:
        return "vazio"
    if brasil is None:
        return "sembr" if ufs else "so"
    return "ok" if ufs else "semuf"


def regra_municipios(n_pib, n_mapa) -> str:
    if n_mapa == 0:
        return "vazio"
    if n_pib == 0:
        return "sem_pib"
    if n_pib < MIN_MUNICIPIOS:
        return "pequeno"
    return "ok"


def regra_recife(cresc_mun, cresc_br) -> str:
    if cresc_mun is None or cresc_br is None:
        return "vazio"
    return "acima" if cresc_mun > cresc_br else "abaixo"


# ------------------------------------------------------------------ textos

TEXTOS = {
    "h1_confirma": (
        "Confirma. Na média de 2015 a 2019, entre {n do H1:0} países, b = {Estimativa do H1:s2} (IC de "
        "{IC inferior do H1:s2} a {IC superior do H1:s2}, p = {p do H1:2}): país mais rico, menos motos."),
    "h1_nulo": (
        "Não confirma. Na média de 2015 a 2019, entre {n do H1:0} países, b = {Estimativa do H1:s2}, com IC de "
        "{IC inferior do H1:s2} a {IC superior do H1:s2} e p = {p do H1:2}. Nesta faixa de renda, a renda não ordena "
        "os países: Itália e Grécia têm muitas motos, Reino Unido e Alemanha poucas, com renda parecida."),
    "h1_contrario": (
        "Não confirma, e o sinal saiu ao contrário: b = {Estimativa do H1:s2} (IC de {IC inferior do H1:s2} a "
        "{IC superior do H1:s2}, p = {p do H1:2}), entre {n do H1:0} países."),
    "curva_pequeno": (
        "Em {Recorte da curva (texto)}, o filtro deixa {Países na curva:0} países, pouco para descrever uma "
        "inclinação."),
    "curva_sobe": (
        "Em {Recorte da curva (texto)}, com {Países na curva:0} países, a inclinação é {Inclinação no recorte:s2} e "
        "r = {Correlação no recorte:s2}, uma relação {Força no recorte}: no desenho, mais renda vem com mais motos. "
        "É descrição, sem teste."),
    "curva_desce": (
        "Em {Recorte da curva (texto)}, com {Países na curva:0} países, a inclinação é {Inclinação no recorte:s2} e "
        "r = {Correlação no recorte:s2}, uma relação {Força no recorte}: no desenho, mais renda vem com menos motos. "
        "É descrição, sem teste."),
    "painel_nulo": (
        "Dentro de cada país, de 1994 a 2024, b = {Estimativa do H1_painel:s2} (IC de {IC inferior do H1_painel:s2} "
        "a {IC superior do H1_painel:s2}, p = {p do H1_painel:2}). Enriquecer não veio junto com perder motos, nem "
        "com ganhar: cada país seguiu o seu caminho."),
    "painel_confirma": (
        "Dentro de cada país, de 1994 a 2024, b = {Estimativa do H1_painel:s2} (IC de {IC inferior do H1_painel:s2} "
        "a {IC superior do H1_painel:s2}): os países que enriqueceram perderam motos por habitante."),
    "painel_contrario": (
        "Dentro de cada país, de 1994 a 2024, b = {Estimativa do H1_painel:s2} (IC de {IC inferior do H1_painel:s2} "
        "a {IC superior do H1_painel:s2}): os países que enriqueceram ganharam motos por habitante."),
    "traj_vazio": "Escolha ao menos um país com dois anos de dados no filtro.",
    "traj_nenhum": (
        "Nenhum dos {Países com trajetória:0} países escolhidos terminou com menos motos por mil habitantes do que "
        "começou."),
    "traj_todos": (
        "Todos os {Países com trajetória:0} países escolhidos terminaram com menos motos por mil habitantes do que "
        "começaram."),
    "traj_parte": (
        "Dos {Países com trajetória:0} países escolhidos, {Países que perderam motos:0} terminaram com menos motos "
        "por mil habitantes do que começaram, e os outros com mais, com renda subindo em quase todos."),
    "razao_exp": (
        "Entre {n do H1_razao:0} países, na média de 2015 a 2019, b = {Estimativa do H1_razao:s2} (IC de "
        "{IC inferior do H1_razao:s2} a {IC superior do H1_razao:s2}, p = {p do H1_razao:2}). O intervalo passa "
        "pelo zero: a troca da moto pelo carro com a renda é pergunta, não resultado."),
    "razao_vazio": "O filtro não deixa país nem UF com razão e renda neste recorte.",
    "razao_ok": "{Países com mais motos que carros:0} dos {Países no gráfico:0} países e {UFs com mais motos que carros:0} das {UFs no gráfico:0} UFs têm mais motos que carros. A maior razão é de {Lugar com a maior razão} ({Maior razão moto/carro:2} motos por carro); o Brasil tem {Razão moto/carro do Brasil:2}.",
    "razao_semuf": "{Países com mais motos que carros:0} dos {Países no gráfico:0} países têm mais motos que carros. A maior razão é de {Lugar com a maior razão} ({Maior razão moto/carro:2} motos por carro); o Brasil tem {Razão moto/carro do Brasil:2}. A renda das UFs só existe de 2013 a 2023.",
    "razao_sembr": "{Países com mais motos que carros:0} dos {Países no gráfico:0} países e {UFs com mais motos que carros:0} das {UFs no gráfico:0} UFs têm mais motos que carros. A maior razão é de {Lugar com a maior razão} ({Maior razão moto/carro:2} motos por carro); o Brasil fica fora deste filtro ou recorte.",
    "razao_so": "{Países com mais motos que carros:0} dos {Países no gráfico:0} países têm mais motos que carros. A maior razão é de {Lugar com a maior razão} ({Maior razão moto/carro:2} motos por carro); o Brasil fica fora deste filtro ou recorte. A renda das UFs só existe de 2013 a 2023.",
    "h2_confirma": (
        "Confirma. Em 2022, nos {n do H2:0} municípios, rho = {Estimativa do H2:s2} (IC de {IC inferior do H2:s2} a "
        "{IC superior do H2:s2}): quanto maior o PIB per capita, menor a fatia das motos na frota. Já as motos por "
        "mil habitantes sobem com a renda (rho = {Estimativa do H2_motos_por_mil:s2}): o município rico tem mais "
        "motos por pessoa, e ainda mais carros."),
    "h2_nulo": (
        "Não confirma. Em 2022, nos {n do H2:0} municípios, rho = {Estimativa do H2:s2} (IC de "
        "{IC inferior do H2:s2} a {IC superior do H2:s2})."),
    "h2_contrario": (
        "Não confirma, com o sinal ao contrário: em 2022, nos {n do H2:0} municípios, rho = {Estimativa do H2:s2} "
        "(IC de {IC inferior do H2:s2} a {IC superior do H2:s2})."),
    "mun_vazio": "Nenhum município com frota no filtro.",
    "mun_sem_pib": (
        "O PIB municipal vai até 2023. Em {Ano dos municípios:a}, a participação mediana das motos nos "
        "{Municípios no mapa:0} municípios do filtro é {Participação mediana dos municípios:%1}; escolha um ano "
        "até 2023 para comparar com a renda."),
    "mun_pequeno": (
        "O filtro deixa {Municípios com PIB:0} municípios com PIB, pouco para comparar quintos de renda. A "
        "participação mediana das motos é {Participação mediana dos municípios:%1}."),
    "mun_ok": (
        "Em {Ano dos municípios:a}, nos {Municípios com PIB:0} municípios do filtro, o quinto mais pobre tem "
        "participação mediana das motos de {Participação mediana no quinto mais pobre:%1}; o quinto mais rico, "
        "{Participação mediana no quinto mais rico:%1}. Spearman no filtro: {Correlação de postos no filtro:s2}."),
    "recife_vazio": "Escolha um município na gaveta de filtros.",
    "recife_acima": (
        "Em {Município em foco}, as motos foram de {Motos no município no primeiro mês:0} em jan/2013 para "
        "{Motos no município no último mês:0} em {Último mês:m} ({Crescimento de motos no município:s%}), mais "
        "rápido que no Brasil ({Crescimento de motos no Brasil:s%}). Os automóveis variaram "
        "{Crescimento de automóveis no município:s%}."),
    "recife_abaixo": (
        "Em {Município em foco}, as motos foram de {Motos no município no primeiro mês:0} em jan/2013 para "
        "{Motos no município no último mês:0} em {Último mês:m} ({Crescimento de motos no município:s%}), mais "
        "devagar que no Brasil ({Crescimento de motos no Brasil:s%}). Os automóveis variaram "
        "{Crescimento de automóveis no município:s%}."),
    "recife_marcos": (
        "Sem marcos de calendário: nenhuma data, como a chegada dos aplicativos, foi conferida em fonte primária, e "
        "o painel não atribui a mudança a nenhuma causa."),
    "como_ler": (
        "Entre países ricos e de renda média, a renda não ordena a frota de motos (H1, p = {p do H1:2}). Entre os "
        "municípios brasileiros, ordena a fatia das motos na frota (H2, rho = {Estimativa do H2:s2}): onde a renda "
        "é menor, a moto pesa mais. Os dois resultados são associação, não causa."),
}


# ------------------------------------------------------------------ DAX

def _p(chave: str) -> str:
    return f"\"<p>\" & {texto_dax(TEXTOS[chave])} & \"</p>\""


def _rotulo(texto: str) -> str:
    return f"\"<div class='r'>{texto}</div>\""


def _cartao(*partes: str) -> str:
    return "\"<div class='cc'><div class='k'>O que isso quer dizer</div>\"\n    & " + "\n    & ".join(partes) + \
        "\n    & \"</div>\""


def _switch(var: str, ramos: dict[str, str]) -> str:
    corpo = ",\n        ".join(f'"{ramo}", {_p(chave)}' for ramo, chave in ramos.items())
    return f"SWITCH (\n        {var},\n        {corpo}\n    )"


def _forca_dax(expr: str) -> str:
    casos = ", ".join(f'_a < {limite}, "{nome}"' for limite, nome in FORCA)
    return f"VAR _a = ABS ( {expr} )\nRETURN\n    IF ( NOT ISBLANK ( {expr} ), SWITCH ( TRUE (), {casos}, \"forte\" ) )"


def _ramo_teste(codigo: str, var: str) -> str:
    return (f"VAR {var} =\n    SWITCH (\n        TRUE (),\n        [Confirma do {codigo}], \"confirma\",\n"
            f"        [IC inferior do {codigo}] <= 0 && [IC superior do {codigo}] >= 0, \"nulo\",\n"
            "        \"contrario\"\n    )\n")


def medidas_conclusoes() -> list[str]:
    M = []

    def add(nome, expr, fmt=None, desc=None, pasta=PASTA, oculta=False):
        M.append(medida(nome, expr, fmt, pasta, desc, oculta))

    for codigo in ("H1", "H1_painel", "H2"):
        add(f"Confirma do {codigo}",
            "NOT ISEMPTY ( CALCULATETABLE ( 'Testes', REMOVEFILTERS ( 'Testes' ), "
            "REMOVEFILTERS ( 'Rótulos dos testes' ), 'Rótulos dos testes'[codigo] = \"" + codigo + "\", "
            "'Testes'[confirma] = TRUE () ) )",
            None, f"Se o teste {codigo} confirmou o sinal esperado no pré-registro", pasta="Testes")
    add("Força no recorte", _forca_dax("[Correlação no recorte]"),
        desc="Força da correlação dos países do recorte em palavras")

    ramos_teste = {"confirma": "confirma", "nulo": "nulo", "contrario": "contrario"}

    add("html Conclusão curva",
        _ramo_teste("H1", "_t")
        + "VAR _n = [Países na curva]\nVAR _b = [Inclinação no recorte]\n"
        f"VAR _r = SWITCH ( TRUE (), ISBLANK ( _b ) || _n < {MIN_PAISES}, \"pequeno\", _b > 0, \"sobe\", \"desce\" )\n"
        "RETURN\n    " + _cartao(
            _rotulo(ESTUDO), _switch("_t", {k: f"h1_{v}" for k, v in ramos_teste.items()}),
            _rotulo(FILTRO), _switch("_r", {r: f"curva_{r}" for r in ("pequeno", "sobe", "desce")})),
        desc="Conclusão da página A curva: o H1 e a inclinação do recorte", oculta=True)
    add("html Conclusão trajetórias",
        _ramo_teste("H1_painel", "_t")
        + "VAR _k = [Países com trajetória]\nVAR _p = [Países que perderam motos]\n"
        "VAR _r = SWITCH ( TRUE (), _k = 0, \"vazio\", _p = 0, \"nenhum\", _p = _k, \"todos\", \"parte\" )\n"
        "RETURN\n    " + _cartao(
            _rotulo("Robustez do H1, pré-registrada"),
            _switch("_t", {k: f"painel_{v}" for k, v in ramos_teste.items()}),
            _rotulo(FILTRO), _switch("_r", {r: f"traj_{r}" for r in ("vazio", "nenhum", "todos", "parte")})),
        desc="Conclusão da página Trajetórias: o painel dentro de cada país e os países escolhidos", oculta=True)
    add("html Conclusão razão",
        "VAR _l = [Lugares no gráfico]\nVAR _u = [UFs no gráfico]\nVAR _b = [Razão moto/carro do Brasil]\n"
        "VAR _r = SWITCH ( TRUE (), _l = 0, \"vazio\", ISBLANK ( _b ), IF ( _u > 0, \"sembr\", \"so\" ), "
        "_u > 0, \"ok\", \"semuf\" )\n"
        "RETURN\n    " + _cartao(_rotulo(EXPLORATORIO), _p("razao_exp"), _rotulo(FILTRO),
                             _switch("_r", {r: f"razao_{r}" for r in ("vazio", "ok", "semuf", "sembr", "so")})),
        desc="Conclusão da página Moto ou carro", oculta=True)
    add("html Conclusão municípios",
        _ramo_teste("H2", "_t")
        + "VAR _np = [Municípios com PIB]\nVAR _nm = [Municípios no mapa]\n"
        f"VAR _r = SWITCH ( TRUE (), _nm = 0, \"vazio\", _np = 0, \"sem_pib\", _np < {MIN_MUNICIPIOS}, \"pequeno\", "
        "\"ok\" )\n"
        "RETURN\n    " + _cartao(
            _rotulo(ESTUDO), _switch("_t", {k: f"h2_{v}" for k, v in ramos_teste.items()}),
            _rotulo(FILTRO), _switch("_r", {r: f"mun_{r}" for r in ("vazio", "sem_pib", "pequeno", "ok")})),
        desc="Conclusão da página Brasil por município: o H2 e os quintos de renda do filtro", oculta=True)
    add("html Conclusão recife",
        "VAR _m = [Crescimento de motos no município]\nVAR _b = [Crescimento de motos no Brasil]\n"
        "VAR _r = SWITCH ( TRUE (), ISBLANK ( _m ) || ISBLANK ( _b ), \"vazio\", _m > _b, \"acima\", \"abaixo\" )\n"
        "RETURN\n    " + _cartao(
            _rotulo("Descritivo, sem teste (H3 do pré-registro)"),
            _switch("_r", {r: f"recife_{r}" for r in ("vazio", "acima", "abaixo")}), _p("recife_marcos")),
        desc="Conclusão da página Recife em foco", oculta=True)
    add("html Conclusão como ler", _cartao(_rotulo("Em uma frase"), _p("como_ler")),
        desc="Resumo do estudo na página Como ler", oculta=True)
    return M
