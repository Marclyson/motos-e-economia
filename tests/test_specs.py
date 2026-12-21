"""Specs Deneb do painel: JSON válido, dataset do Power BI, campos que o visual recebe e cores da marca."""

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts" / "pbip"))

import specs

# campos que cada visual recebe (relatorio.py) e precisam ser os únicos usados na spec
CAMPOS = {
    "curva_paises": ["País", "Destaque", "Motos por mil (país)", "PIB PPC (país)", "Estimativa do H1",
                     "Intercepto do H1"],
    "trajetorias": ["País", "Ano", "Motos por mil (ano)", "PIB PPC (ano)", "Carros por mil (ano)"],
    "caminhos": ["País", "Ano", "Motos por mil (ano)", "PIB PPC (ano)"],
}
CAMPOS_FLORESTA = ["Teste", "ordem_teste", "Estimativa do teste", "IC inferior do teste", "IC superior do teste",
                   "p do teste", "n do teste", "Estatística do teste", "Grupo do teste", "Hipótese do teste",
                   "Resultado do teste"]
# cores permitidas: marca Dome (preto, amarelo e cinzas quentes)
CORES = {"#191919", "#252423", "#F2C811", "#967100", "#8A6D00", "#C8A400", "#FFFFFF", "#605E5C", "#8A8886",
         "#A19F9D", "#C8C6C4", "#E1DFDD", "#EDEBE9", "#F6F5F3", "#3C3C41", "#323130", "#7A7574", "#D2D0CE"}


def _spec(nome):
    return getattr(specs, nome)()


def _campos_usados(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "field" and isinstance(v, str):
                out.add(v)
            elif k in ("fold",) and isinstance(v, list):
                out.update(v)
            else:
                _campos_usados(v, out)
    elif isinstance(o, list):
        for v in o:
            _campos_usados(v, out)
    return out


def _gerados(o, out):
    """Nomes criados dentro da spec (calculate, fold, regression...)."""
    if isinstance(o, dict):
        for k in ("as",):
            v = o.get(k)
            if isinstance(v, str):
                out.add(v)
            elif isinstance(v, list):
                out.update(v)
        if "fold" in o:
            out.update(o.get("as", ["key", "value"]))
        if "regression" in o:
            out.update([o["regression"], o["on"]])
        for v in o.values():
            _gerados(v, out)
    elif isinstance(o, list):
        for v in o:
            _gerados(v, out)
    return out


def _todas():
    out = {nome: _spec(nome) for nome in CAMPOS}
    out["floresta_h1"] = specs.floresta_testes("H1")
    out["floresta_h2"] = specs.floresta_testes("H2")
    return out


def _campos(nome):
    return CAMPOS_FLORESTA if nome.startswith("floresta") else CAMPOS[nome]


def test_specs_existem_e_sao_json_valido():
    for nome, spec in _todas().items():
        texto = json.dumps(spec, ensure_ascii=False)
        assert json.loads(texto) == spec
        assert spec["data"] == {"name": "dataset"}, nome


def test_so_usam_campos_do_visual():
    for nome, spec in _todas().items():
        sobra = _campos_usados(spec, set()) - set(_campos(nome)) - _gerados(spec, set())
        assert not sobra, f"{nome}: campos que o visual não recebe: {sorted(sobra)}"


def test_sem_aggregate_na_curva():
    """aggregate cria linhas novas sem identidade e a página de dica deixa de receber o país."""
    assert '"aggregate"' not in json.dumps(_spec("curva_paises"))


def test_cores_da_marca_sem_verde():
    for nome, spec in _todas().items():
        for c in re.findall(r"#[0-9A-Fa-f]{6}", json.dumps(spec)):
            assert c.upper() in CORES, f"{nome}: cor fora da paleta {c}"


def test_curva_em_log_log_como_o_h1_e_brasil_em_amarelo():
    spec = _spec("curva_paises")
    texto = json.dumps(spec, ensure_ascii=False)
    assert texto.count('"log"') >= 2 and "Intercepto do H1" in texto
    cor = spec["layer"][1]["encoding"]["color"]["scale"]
    assert cor["range"][cor["domain"].index("Brasil")] == specs.AMARELO


def test_floresta_filtra_a_hipotese_e_tem_linha_do_zero():
    for h in ("H1", "H2"):
        spec = specs.floresta_testes(h)
        assert f"== '{h}'" in spec["transform"][0]["filter"]
        assert spec["layer"][0]["encoding"]["x"] == {"datum": 0, "type": "quantitative"}
