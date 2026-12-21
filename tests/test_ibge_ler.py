import json
from pathlib import Path

import duckdb
import pytest

from mee.ibge_ler import gravar, ler_sidra, populacao

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "ibge"


def carregar(nome):
    with open(FIXTURES / nome, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def fontes():
    est = ler_sidra(carregar("sidra_6579.json"), "9324")
    cen = ler_sidra(carregar("sidra_4709.json"), "93")
    pib = ler_sidra(carregar("sidra_5938.json"), "37")
    return est, cen, pib


def test_recife_estimativa(fontes):
    est, cen, _ = fontes
    pop = populacao(est, cen)
    assert pop[(2611606, 2026)] == (1588983, "estimativa")
    assert pop[(2611606, 2021)] == (1661017, "estimativa")
    assert pop[(2611606, 2024)] == (1587707, "estimativa")
    assert pop[(2611606, 2022)] == (1488920, "censo")


def test_recife_2023_interpolada(fontes):
    est, cen, _ = fontes
    pop = populacao(est, cen)
    assert pop[(2611606, 2023)] == (1537520, "interpolada")


def test_interpolacao_sintetica():
    pop = populacao([(7, 2024, 104040)], [(7, 2022, 100000)])
    assert pop[(7, 2022)] == (100000, "censo")
    assert pop[(7, 2023)] == (102000, "interpolada")


def test_pib_recife_2023(fontes):
    _, _, pib = fontes
    assert (2611606, 2023, 66351305) in pib


def test_silver_recife_2023(fontes):
    est, cen, pib = fontes
    con = duckdb.connect()
    gravar(con, est, cen, pib)
    linha = con.execute(
        "SELECT populacao, fonte_populacao, pib_mil_reais, pib_per_capita FROM municipio_ano "
        "WHERE codigo_ibge = 2611606 AND ano = 2023"
    ).fetchone()
    assert linha[0] == 1537520
    assert linha[1] == "interpolada"
    assert linha[2] == 66351305
    assert linha[3] == pytest.approx(66351305 * 1000 / 1537520)


def test_silver_dois_municipios_2023(fontes):
    est, cen, pib = fontes
    con = duckdb.connect()
    gravar(con, est, cen, pib)
    codigos = {
        r[0]
        for r in con.execute("SELECT DISTINCT codigo_ibge FROM municipio_ano WHERE ano = 2023").fetchall()
    }
    assert codigos == {2600054, 2611606}


def test_abreu_e_lima_2023(fontes):
    est, cen, pib = fontes
    pop = populacao(est, cen)
    assert pop[(2600054, 2023)][1] == "interpolada"
    con = duckdb.connect()
    gravar(con, est, cen, pib)
    linha = con.execute(
        "SELECT populacao, pib_mil_reais FROM municipio_ano WHERE codigo_ibge = 2600054 AND ano = 2023"
    ).fetchone()
    assert linha[0] == pop[(2600054, 2023)][0]
    assert linha[1] == 2129775


def test_v_traco_vira_none():
    linhas = [
        {"D1C": "Município (Código)", "D2C": "Variável (Código)", "D3C": "Ano (Código)", "V": "Valor"},
        {"D1C": "2611606", "D2C": "9324", "D3C": "2021", "V": "-"},
    ]
    tuplas = ler_sidra(linhas, "9324")
    assert tuplas == [(2611606, 2021, None)]
    assert populacao(tuplas, []) == {}


def test_d2c_errado_da_erro():
    linhas = carregar("sidra_6579.json")
    linhas[1]["D2C"] = "9999"
    with pytest.raises(ValueError):
        ler_sidra(linhas, "9324")


def test_cabecalho_sem_colunas_da_erro():
    with pytest.raises(ValueError):
        ler_sidra([{"D1C": "x", "D2C": "y"}], "9324")
