"""Gerador do painel (scripts/pbip): PBIP válido, páginas, gaveta, tour, números dinâmicos e regras das conclusões."""

import json
import re
import sys
from pathlib import Path

import duckdb
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts" / "pbip"))

import conclusoes
import gerar_pbip
import medidas
import modelo
import rodapes
import tour_medidas
import visuais_html

PAGINAS = ["curva", "trajetorias", "razao", "municipios", "recife", "como_ler"]
TOUR = json.loads((RAIZ / "scripts" / "pbip" / "tour.json").read_text(encoding="utf-8"))["paginas"]
# constantes do método que podem aparecer escritas; todo número que vem dos dados entra como {Medida:formato}
CONSTANTES = ("H1", "H2", "H3", "95 %", "20 %", "10 %", "5 %", "15 mil", "2015 a 2019", "1994 a 2024", "1994 a 2025",
              "2013 a 2023", "jan/2013", "2013", "2010 a 2012", "2010", "2014", "2022", "2023", "2021", "100", "0,1", "0,3",
              "0,5", "−0,5", "−1", "linha do 1", "do 1", "acima de 1", "Acima de 1", "11 testes", "10.000", "2026", "× 100")


@pytest.fixture(scope="module")
def gerado(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("pbip", numbered=True)
    codigo = gerar_pbip.gerar(pasta)
    return pasta, codigo


def _rel(pasta):
    return pasta / f"{gerar_pbip.NOME}.Report" / "definition"


def _visual(pasta, pagina, nome):
    return json.loads((_rel(pasta) / "pages" / pagina / "visuals" / nome / "visual.json").read_text(encoding="utf-8"))


def _todas_as_medidas() -> str:
    tour = json.loads((RAIZ / "scripts" / "pbip" / "tour.json").read_text(encoding="utf-8"))
    return "".join(medidas.medidas() + visuais_html.medidas_html() + visuais_html.medidas_apoio_html()
                   + conclusoes.medidas_conclusoes() + rodapes.medidas_rodapes() + tour_medidas.medidas_tour(tour)
                   + [gerar_pbip.filtros_botao()])


def _nomes():
    return {m.strip("'").replace("''", "'") for m in re.findall(r"\tmeasure ('(?:[^']|'')+'|\S+)", _todas_as_medidas())}


def _sem_numeros_permitidos(texto):
    texto = tour_medidas.MARCA.sub("", texto)
    texto = re.sub(r"\[[^\]]+\]", "", texto)
    for c in sorted(CONSTANTES, key=len, reverse=True):
        texto = texto.replace(c, "")
    return texto


# ------------------------------------------------------------------ PBIP gerado

def test_gera_pbip_que_passa_nos_tres_validadores(gerado):
    _, codigo = gerado
    assert codigo == 0


def test_paginas_trilho_e_dicas(gerado):
    pasta, _ = gerado
    rel = _rel(pasta)
    ordem = json.loads((rel / "pages" / "pages.json").read_text(encoding="utf-8"))["pageOrder"]
    assert ordem[:6] == PAGINAS and {"dica_pais", "dica_municipio"} <= set(ordem)
    for pagina in PAGINAS:
        destinos = set()
        for f in (rel / "pages" / pagina / "visuals").glob("nav_*/visual.json"):
            link = json.loads(f.read_text(encoding="utf-8"))["visual"]["visualContainerObjects"].get("visualLink")
            if link:
                destinos.add(link[0]["properties"]["navigationSection"]["expr"]["Literal"]["Value"].strip("'"))
        assert destinos == set(PAGINAS), pagina
    v = _visual(pasta, "curva", "curva")
    assert v["visual"]["visualContainerObjects"]["visualTooltip"][0]["properties"]["section"]["expr"]["Literal"][
        "Value"] == "'dica_pais'"


def test_gaveta_com_padroes_do_briefing(gerado):
    pasta, _ = gerado
    for pagina in PAGINAS[:-1]:
        assert _visual(pasta, pagina, "filtros_gaveta")["isHidden"] is True
    assert not (_rel(pasta) / "pages" / "como_ler" / "visuals" / "filtros_gaveta").exists()

    def valores(pagina, nome):
        f = _visual(pasta, pagina, nome)["visual"]["objects"]["general"][0]["properties"]["filter"]["filter"]
        return [v[0]["Literal"]["Value"] for v in f["Where"][0]["Condition"]["In"]["Values"]]

    assert valores("curva", "filtro_recorte") == [f"'{modelo.MEDIA_H1}'"]
    assert valores("municipios", "filtro_ano_mun") == ["2022L"]
    assert valores("recife", "filtro_municipio") == ["'Recife (PE)'"]
    assert valores("trajetorias", "filtro_paises") == [f"'{n}'" for n in modelo.TRAJETORIA_PADRAO]
    sync = {_visual(pasta, p, "filtro_recorte")["visual"]["syncGroup"]["groupName"] for p in ("curva", "razao")}
    assert sync == {"Recorte"}


def test_tour_em_todas_as_paginas_com_balao_dinamico(gerado):
    pasta, _ = gerado
    for pagina, info in TOUR.items():
        nomes = {p.name for p in (_rel(pasta) / "pages" / pagina / "visuals").iterdir()}
        assert f"tour_{info['sigla']}_btn_doc" in nomes, pagina
        for k, passo in enumerate(info["passos"], 1):
            assert passo["visual"] in nomes, (pagina, passo["visual"])
            balao = _visual(pasta, pagina, f"tour_{info['sigla']}_{k}_balao")
            assert f"_tour {info['sigla']} {k}" in json.dumps(balao["visual"]["query"], ensure_ascii=False)


def test_specs_usam_so_campos_projetados(gerado):
    from test_specs import _campos_usados, _gerados

    pasta, _ = gerado
    vistos = 0
    for f in (_rel(pasta) / "pages").glob("*/visuals/*/visual.json"):
        v = json.loads(f.read_text(encoding="utf-8")).get("visual", {})
        if not v.get("visualType", "").startswith("deneb"):
            continue
        vistos += 1
        campos = {p["nativeQueryRef"] for p in v["query"]["queryState"]["dataset"]["projections"]}
        spec = json.loads(v["objects"]["vega"][0]["properties"]["jsonSpec"]["expr"]["Literal"]["Value"][1:-1]
                          .replace("''", "'"))
        sobra = _campos_usados(spec, set()) - _gerados(spec, set()) - campos
        assert not sobra, f"{f.parent.name}: {sorted(sobra)}"
    assert vistos == 9


def test_nomes_unicos_sem_diferenca_de_maiusculas(gerado):
    pasta, _ = gerado
    for f in (pasta / f"{gerar_pbip.NOME}.SemanticModel" / "definition" / "tables").glob("*.tmdl"):
        nomes = re.findall(r"^\t(?:column|measure) (?:'((?:[^']|'')+)'|([^\s=]+))", f.read_text(encoding="utf-8"),
                           re.MULTILINE)
        nomes = [(a or b).lower() for a, b in nomes]
        assert len(nomes) == len(set(nomes)), f.name


# ------------------------------------------------------------------ textos dinâmicos

def test_textos_citam_medidas_que_existem_e_nenhum_numero_escrito():
    nomes = _nomes()
    textos = list(conclusoes.TEXTOS.values()) + list(rodapes.TEXTOS.values())
    for info in TOUR.values():
        for passo in info["passos"]:
            textos += [passo[c] for c in ("titulo", "mostra", "ler", "logica", "atencao")]
    for t in textos:
        for m in tour_medidas.medidas_citadas(t):
            assert m in nomes, f"medida inexistente {m!r} em: {t[:60]}"
        sobra = _sem_numeros_permitidos(t)
        assert not re.search(r"\d", sobra), f"número escrito no texto: {sobra[:120]}"


def test_medidas_sem_nome_repetido():
    nomes = re.findall(r"\tmeasure ('(?:[^']|'')+'|\S+)", _todas_as_medidas())
    assert len(nomes) == len(set(nomes))


def test_todo_teste_da_gold_tem_rotulo():
    arq = RAIZ / "gold" / "resultado_testes.parquet"
    if not arq.exists():
        pytest.skip("gold não exportada")
    gold = {r[0] for r in duckdb.execute(f"SELECT teste FROM '{arq.as_posix()}'").fetchall()}
    assert gold == {t for t, *_ in modelo.TESTES}


# ------------------------------------------------------------------ regras das conclusões

def test_regra_teste_um_caso_por_ramo():
    assert conclusoes.regra_teste(True, -0.66, -0.62) == "confirma"
    assert conclusoes.regra_teste(False, -0.34, 1.22) == "nulo"  # H1 como saiu
    assert conclusoes.regra_teste(False, 0.10, 0.16) == "contrario"


def test_forca_nos_limites():
    assert [conclusoes.forca(r) for r in (0.05, -0.1, 0.29, 0.3, 0.5, -0.64)] == \
        ["desprezível", "fraca", "fraca", "moderada", "forte", "forte"]


def test_regras_de_filtro():
    assert conclusoes.regra_recorte(9, 0.4) == "pequeno"
    assert conclusoes.regra_recorte(48, None) == "pequeno"
    assert conclusoes.regra_recorte(48, 0.44) == "sobe" and conclusoes.regra_recorte(48, -0.2) == "desce"
    assert [conclusoes.regra_trajetorias(*a) for a in ((0, 0), (6, 0), (6, 6), (6, 2))] == \
        ["vazio", "nenhum", "todos", "parte"]
    assert [conclusoes.regra_municipios(*a) for a in ((0, 0), (0, 5570), (12, 12), (5570, 5570))] == \
        ["vazio", "sem_pib", "pequeno", "ok"]
    assert [conclusoes.regra_razao(*a) for a in ((0, 0, None), (48, 27, 0.41), (40, 0, 0.4), (33, 27, None), (30, 0, None))] == \
        ["vazio", "ok", "semuf", "sembr", "so"]
    assert conclusoes.regra_recife(0.9, 0.6) == "acima" and conclusoes.regra_recife(0.3, 0.6) == "abaixo"


def test_dax_das_conclusoes_usa_os_limites_e_todos_os_ramos():
    texto = "".join(conclusoes.medidas_conclusoes())
    assert f"_n < {conclusoes.MIN_PAISES}" in texto and f"_np < {conclusoes.MIN_MUNICIPIOS}" in texto
    for chave in conclusoes.TEXTOS:
        ramo = chave.split("_", 1)[1] if "_" in chave else chave
        assert f'"{ramo}"' in texto or chave in ("razao_exp", "recife_marcos", "como_ler"), chave


def test_regressao_do_recorte_separa_b_de_r():
    """A inclinação usa SUM(xy)/SUM(xx); a correlação divide também por SUM(yy). Trocar uma pela outra passa
    despercebido quando r e b têm o mesmo sinal."""
    b = medidas.ols("T", "[x]", "[y]", "b")
    r = medidas.ols("T", "[x]", "[y]", "r")
    assert "DIVIDE ( _sxy, _sxx )" in b and "SQRT ( _sxx * _syy )" in r
    assert "LN ( MAX ( [@x], 0.000001 ) )" in b  # LN protegido do zero
