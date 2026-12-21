"""Specs das paginas 3, 4 e 5: JSON valido, dataset do Power BI, campos e cores da marca."""

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts" / "pbip"))
sys.path.insert(0, str(RAIZ / "tests"))

import specs_paginas
from test_specs import CORES, _campos_usados, _gerados

# campos que cada visual recebe (relatorio.py) e precisam ser os unicos usados na spec
CAMPOS = {
    "razao_lugares": ["Lugar", "chave", "tipo", "destaque", "Raz\u00e3o moto/carro",
                      "PIB PPC (lugar)", "Motos por mil (lugar)", "Carros por mil (lugar)"],
    "mapa_municipios": ["Munic\u00edpio (UF)", "UF", "Regi\u00e3o", "latitude", "longitude",
                        "Participa\u00e7\u00e3o das motos", "PIB per capita municipal",
                        "Motos por mil hab. (munic\u00edpios)", "Popula\u00e7\u00e3o (munic\u00edpios)"],
    "dispersao_municipios": ["Munic\u00edpio (UF)", "UF", "Regi\u00e3o", "Participa\u00e7\u00e3o das motos",
                             "PIB per capita municipal", "Motos por mil hab. (munic\u00edpios)",
                             "Popula\u00e7\u00e3o (munic\u00edpios)"],
    "indices_frota": ["M\u00eas", "\u00cdndice de motos no munic\u00edpio", "\u00cdndice de motos na UF",
                      "\u00cdndice de motos no Brasil", "\u00cdndice de autom\u00f3veis no munic\u00edpio",
                      "\u00cdndice de autom\u00f3veis na UF", "\u00cdndice de autom\u00f3veis no Brasil",
                      "Munic\u00edpio em foco"],
    "frota_municipio": ["M\u00eas", "Motos no munic\u00edpio", "Autom\u00f3veis no munic\u00edpio",
                        "Ciclomotores no munic\u00edpio", "Munic\u00edpio em foco"],
}


def _spec(nome):
    return getattr(specs_paginas, nome)()


def _todas():
    return {nome: _spec(nome) for nome in CAMPOS}


def _escalas_log_por_canal(spec):
    achados = []

    def andar(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "encoding" and isinstance(v, dict):
                    for canal, cfg in v.items():
                        if isinstance(cfg, dict) and cfg.get("scale", {}).get("type") == "log":
                            achados.append(canal)
                andar(v)
        elif isinstance(o, list):
            for item in o:
                andar(item)

    andar(spec)
    return achados


def test_specs_paginas_existem_e_sao_json_valido():
    for nome, spec in _todas().items():
        texto = json.dumps(spec, ensure_ascii=False)
        assert json.loads(texto) == spec
        assert spec["data"] == {"name": "dataset"}, nome


def test_so_usam_campos_do_visual():
    for nome, spec in _todas().items():
        sobra = _campos_usados(spec, set()) - set(CAMPOS[nome]) - _gerados(spec, set())
        assert not sobra, f"{nome}: campos que o visual nao recebe: {sorted(sobra)}"


def test_sem_aggregate():
    for nome, spec in _todas().items():
        assert '"aggregate"' not in json.dumps(spec), nome


def test_cores_da_marca():
    for nome, spec in _todas().items():
        for c in re.findall(r"#[0-9A-Fa-f]{6}", json.dumps(spec)):
            assert c.upper() in CORES, f"{nome}: cor fora da paleta {c}"


def test_razao_lugares_escala_log_no_y_e_regra_em_y_1():
    spec = _spec("razao_lugares")
    texto = json.dumps(spec)
    assert "y" in _escalas_log_por_canal(spec)
    assert '"datum": 1' in texto
    escala = spec["layer"][2]["encoding"]["color"]["scale"]
    assert escala["range"][escala["domain"].index("Brasil")] == specs_paginas.AMARELO


def test_mapa_municipios_projection_e_canais_geograficos():
    spec = _spec("mapa_municipios")
    proj = spec["projection"]
    assert proj["type"] == "mercator" and "fit" not in proj
    # enquadramento fixo do Brasil: o centro cai dentro do país, e a escala depende do tamanho do visual
    assert -74 < proj["center"][0] < -34 and -34 < proj["center"][1] < 6
    assert "width" in proj["scale"]["expr"] and "height" in proj["scale"]["expr"]
    enc = spec["encoding"]
    assert "longitude" in enc and "latitude" in enc


def test_dispersao_municipios_tem_loess():
    assert "loess" in json.dumps(_spec("dispersao_municipios"))


def test_indices_frota_regra_em_100_e_strokedash():
    spec = _spec("indices_frota")
    texto = json.dumps(spec)
    assert '"datum": 100' in texto
    assert "strokeDash" in texto
