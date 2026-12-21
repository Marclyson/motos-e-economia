import json
from pathlib import Path

import duckdb
import pytest

from mee.bm_ler import baixar_bm, ler_bm
from mee.itf_ler import gravar, ler_itf, ler_paises

FIXTURES = Path(__file__).resolve().parent / "fixtures"
BM = FIXTURES / "bm"
ITF = FIXTURES / "itf" / "itf_amostra.csv"
PAISES = Path(__file__).resolve().parent.parent / "referencias" / "paises.csv"


def carregar_bm(indicador):
    with open(BM / f"bm_{indicador}.json", encoding="utf-8") as f:
        return json.load(f)


def itf_por(iso3, ano, tipo):
    for linha in ler_itf(ITF.read_text(encoding="utf-8-sig")):
        if linha[0] == iso3 and linha[1] == ano and linha[2] == tipo:
            return linha
    raise AssertionError(f"não achei {iso3} {ano} {tipo}")


def test_paises_csv():
    paises = ler_paises()
    assert len(paises) == 56
    assert sum(1 for _, _, d, _ in paises if d == "sim") == 15
    assert all(g != "" for _, _, d, g in paises if d == "sim")
    assert all(g == "" for _, _, d, g in paises if d != "sim")


def test_itf_japao_2024_motos():
    iso3, ano, tipo, valor, status = itf_por("JPN", 2024, "motos")
    assert (iso3, ano, tipo) == ("JPN", 2024, "motos")
    assert valor == pytest.approx(83.59, abs=0.01)
    assert status == ""


def test_itf_india_2022_motos():
    _, _, _, valor, _ = itf_por("IND", 2022, "motos")
    assert valor == pytest.approx(184.77, abs=0.01)


def test_itf_brasil_2014():
    _, _, _, motos, _ = itf_por("BRA", 2014, "motos")
    assert motos == pytest.approx(115.09, abs=0.01)
    _, _, _, carros, _ = itf_por("BRA", 2014, "carros")
    assert carros == pytest.approx(273.7, abs=0.1)


def test_itf_paises_baixos_2018_status_b():
    _, _, _, _, status = itf_por("NLD", 2018, "motos")
    assert status == "B"


def test_itf_unit_medida_errado_da_erro():
    texto = (
        "REF_AREA,UNIT_MEASURE,VEHICLE_TYPE,TIME_PERIOD,OBS_VALUE,OBS_STATUS\n"
        "BRA,10P6USD,CARS,2020,100,\n"
    )
    with pytest.raises(ValueError):
        ler_itf(texto)


def test_itf_sem_coluna_da_erro():
    texto = "REF_AREA,TIME_PERIOD,OBS_VALUE\nBRA,2020,100\n"
    with pytest.raises(ValueError):
        ler_itf(texto)


def test_bm_brasil_2024():
    dados = carregar_bm("NY.GDP.PCAP.PP.KD")
    tuplas = ler_bm(dados, "NY.GDP.PCAP.PP.KD")
    registro = [t for t in tuplas if t[0] == "BRA" and t[1] == 2024 and t[2] == "NY.GDP.PCAP.PP.KD"]
    assert registro
    assert registro[0][3] == pytest.approx(19652.37, abs=0.01)

    pop = ler_bm(carregar_bm("SP.POP.TOTL"), "SP.POP.TOTL")
    registro = [t for t in pop if t[0] == "BRA" and t[1] == 2024 and t[2] == "SP.POP.TOTL"]
    assert registro and registro[0][3] == 211998573


def test_bm_lie_sem_pib():
    tuplas = ler_bm(carregar_bm("NY.GDP.PCAP.PP.KD"), "NY.GDP.PCAP.PP.KD")
    lie = [t for t in tuplas if t[0] == "LIE" and t[2] == "NY.GDP.PCAP.PP.KD"]
    assert lie and all(t[3] is None for t in lie)


def test_bm_ignora_iso3_vazio():
    resposta = [
        {"page": 1, "pages": 1},
        [
            {"countryiso3code": "", "date": "2024", "value": 1.0},
            {"countryiso3code": "BRA", "date": "2024", "value": 2.0},
        ],
    ]
    assert ler_bm(resposta, "X") == [("BRA", 2024, "X", 2.0)]


def test_baixar_bm_duas_paginas():
    def buscar(url):
        if "page=1" in url:
            return json.dumps(
                [{"page": 1, "pages": 2}, [{"countryiso3code": "BRA", "date": "2024", "value": 1.0}]]
            )
        return json.dumps(
            [{"page": 2, "pages": 2}, [{"countryiso3code": "IND", "date": "2024", "value": 2.0}]]
        )

    tuplas = baixar_bm("NY.GDP.PCAP.PP.KD", buscar=buscar)
    assert sorted(tuplas) == [
        ("BRA", 2024, "NY.GDP.PCAP.PP.KD", 1.0),
        ("IND", 2024, "NY.GDP.PCAP.PP.KD", 2.0),
    ]


def test_silver_com_fixtures():
    itf = ler_itf(ITF.read_text(encoding="utf-8-sig"))
    bm = []
    for _, indicador in (("pib_ppc", "NY.GDP.PCAP.PP.KD"), ("populacao", "SP.POP.TOTL")):
        bm.extend(ler_bm(carregar_bm(indicador), indicador))
    paises = ler_paises()
    con = duckdb.connect()
    gravar(con, itf, bm, paises)

    japao = con.execute(
        "SELECT motos_por_mil, pib_ppc FROM pais_ano WHERE iso3 = 'JPN' AND ano = 2024"
    ).fetchone()
    assert japao is not None
    assert japao[0] == pytest.approx(83.59, abs=0.01)
    assert japao[1] is not None

    lie = con.execute(
        "SELECT pib_ppc FROM pais_ano WHERE iso3 = 'LIE' AND ano = 2024"
    ).fetchone()
    assert lie is not None and lie[0] is None


def test_silver_iso3_desconhecido_da_erro():
    con = duckdb.connect()
    itf = [("XXX", 2020, "motos", 1.0, "")]
    with pytest.raises(ValueError):
        gravar(con, itf, [], ler_paises())
