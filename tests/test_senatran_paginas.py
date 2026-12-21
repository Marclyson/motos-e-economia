from pathlib import Path

import pytest

from mee.senatran_paginas import escolher

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def meses(ano):
    html = (FIXTURES / f"senatran_{ano}.html").read_text(encoding="utf-8")
    return {mes: (nome, url) for _, mes, nome, url in escolher(html, ano)}


def test_2013_doze_meses_e_url_absoluta():
    m = meses(2013)
    assert sorted(m) == list(range(1, 13))
    assert m[1][0] == "frotamunic-jan-2013.zip"
    assert m[8][0] == "frotamunic2013_agosto.zip"
    assert all(url.startswith("https://www.gov.br/") for _, url in m.values())


def test_2014_abril_nao_pega_ano_de_fabricacao():
    m = meses(2014)
    assert sorted(m) == list(range(1, 13))
    assert m[4][0] == "frotamunicabr-2014.xlsx"
    assert m[10][0] == "frota_por_municipio_e_tipo_out_2014.xlsx"


def test_2020_dezembro_reg_munic_e_nao_reg_uf():
    m = meses(2020)
    assert sorted(m) == list(range(1, 13))
    nome, url = m[12]
    assert nome == "frota-reg-munic-tipo-modelo-07-dezembro2020.xls"
    assert url.startswith("https://www.gov.br/transportes/")
    assert not any("reg-uf" in n for n, _ in m.values())


def test_2026_dez_meses_e_marco_sem_cedilha():
    m = meses(2026)
    assert sorted(m) == list(range(1, 11))
    assert m[3][0] == "frota_por_municipio_e_tipo_maro_2026.xlsx"


def test_dois_arquivos_de_municipio_no_mesmo_mes_da_erro():
    html = '<a href="/x/frotamunic-jan-2013.zip">a</a><a href="/y/frota_munic_janeiro_2013.xls">b</a>'
    with pytest.raises(ValueError, match="dois arquivos"):
        escolher(html, 2013)
