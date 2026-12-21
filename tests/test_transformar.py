from datetime import date

import duckdb
import pytest

from mee.transformar import FONTES_CSV, transformar

COLUNAS_FROTA = ["codigo_ibge", "uf", "municipio", "ano", "mes", "data", "total", "automovel", "bonde",
                 "caminhao", "caminhao_trator", "caminhonete", "camioneta", "chassi_plataf", "ciclomotor",
                 "micro_onibus", "motocicleta", "motoneta", "onibus", "quadriciclo", "reboque",
                 "semi_reboque", "side_car", "outros", "trator_estei", "trator_rodas", "triciclo", "utilitario"]
PLACEHOLDERS = ", ".join(["?"] * len(COLUNAS_FROTA))


def _montar(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        "CREATE TABLE frota_municipio_mes ("
        "codigo_ibge INTEGER, uf VARCHAR, municipio VARCHAR, ano INTEGER, mes INTEGER, data DATE,"
        " total BIGINT, automovel BIGINT, bonde BIGINT, caminhao BIGINT, caminhao_trator BIGINT,"
        " caminhonete BIGINT, camioneta BIGINT, chassi_plataf BIGINT, ciclomotor BIGINT,"
        " micro_onibus BIGINT, motocicleta BIGINT, motoneta BIGINT, onibus BIGINT, quadriciclo BIGINT,"
        " reboque BIGINT, semi_reboque BIGINT, side_car BIGINT, outros BIGINT, trator_estei BIGINT,"
        " trator_rodas BIGINT, triciclo BIGINT, utilitario BIGINT)"
    )
    con.execute(
        "CREATE TABLE municipio_ano ("
        "codigo_ibge INTEGER, ano INTEGER, populacao BIGINT, fonte_populacao VARCHAR,"
        " pib_mil_reais BIGINT, pib_per_capita DOUBLE)"
    )
    con.execute(
        "CREATE TABLE pais_ano ("
        "iso3 VARCHAR, nome VARCHAR, destacado BOOLEAN, grupo VARCHAR, ano INTEGER,"
        " motos_por_mil DOUBLE, status_motos VARCHAR, carros_por_mil DOUBLE, status_carros VARCHAR,"
        " pib_ppc DOUBLE, populacao DOUBLE, urbanizacao DOUBLE, densidade DOUBLE, fonte_frota VARCHAR)"
    )
    con.execute(
        "CREATE TABLE bronze_bm (iso3 VARCHAR, ano INTEGER, indicador VARCHAR, valor DOUBLE)"
    )
    con.execute(
        "CREATE TABLE ref_pais (iso3 VARCHAR, nome VARCHAR, destacado BOOLEAN, grupo VARCHAR)"
    )
    con.execute(
        "CREATE TABLE ref_municipio_ibge (codigo_ibge INTEGER, nome VARCHAR, uf VARCHAR)"
    )


def _frota(ano: int, mes: int, uf: str = "PE", municipio: str = "RECIFE", codigo_ibge: int | None = 2611606,
           **tipos) -> tuple:
    dados = {c: None for c in COLUNAS_FROTA}
    dados.update({"uf": uf, "municipio": municipio, "ano": ano, "mes": mes,
                  "data": date(ano, mes, 1), "codigo_ibge": codigo_ibge})
    dados.update({"total": 0, **{c: 0 for c in COLUNAS_FROTA[7:]}, **tipos})
    return tuple(dados[c] for c in COLUNAS_FROTA)


def _inserir_frota(con, *linhas):
    for linha in linhas:
        con.execute(f"INSERT INTO frota_municipio_mes VALUES ({PLACEHOLDERS})", linha)


def test_motos_nao_somam_ciclomotor_e_carros_sao_automovel_camioneta_caminhonete():
    con = duckdb.connect()
    _montar(con)
    _inserir_frota(con, _frota(2014, 12, motocicleta=10, motoneta=5, ciclomotor=100,
                               automovel=100, camioneta=50, caminhonete=25, total=200))
    con.execute("INSERT INTO municipio_ano VALUES (2611606, 2014, 1000, 'IBGE', NULL, NULL)")
    transformar(con, FONTES_CSV)
    motos, ciclomotor, automoveis, carros, total, participacao = con.execute(
        "SELECT motos, ciclomotor, automoveis, carros, total, participacao_motos "
        "FROM gold_frota_municipio_mes"
    ).fetchone()
    assert (motos, ciclomotor, automoveis, carros, total) == (15, 100, 100, 175, 200)
    assert participacao == pytest.approx(0.075)


def test_mes_referencia_dezembro_e_ano_parcial_em_outubro():
    con = duckdb.connect()
    _montar(con)
    _inserir_frota(con,
                   _frota(2024, 1, motocicleta=1, total=1),
                   _frota(2024, 10, motocicleta=7, total=7),
                   _frota(2024, 12, motocicleta=3, total=3),
                   _frota(2025, 1, motocicleta=1, total=1),
                   _frota(2025, 10, motocicleta=4, total=4))
    con.execute("INSERT INTO municipio_ano VALUES (2611606, 2024, 1000, 'IBGE', NULL, NULL)")
    con.execute("INSERT INTO municipio_ano VALUES (2611606, 2025, 1000, 'IBGE', NULL, NULL)")
    transformar(con, FONTES_CSV)
    linhas = con.execute(
        "SELECT ano, mes_referencia, parcial, motos FROM gold_municipio_ano ORDER BY ano"
    ).fetchall()
    assert linhas == [(2024, 12, False, 3), (2025, 10, True, 4)]


def test_brasil_senatran_inclui_linha_sem_codigo_e_populacao_municipal():
    con = duckdb.connect()
    _montar(con)
    _inserir_frota(con,
                   _frota(2014, 12, motocicleta=8, motoneta=2, total=50),
                   _frota(2014, 12, uf="MUNICIPIO NAO INFORMADO", municipio=None, codigo_ibge=None,
                          motocicleta=3, motoneta=2, total=30))
    con.execute("INSERT INTO municipio_ano VALUES (2611606, 2014, 600, 'IBGE', NULL, NULL)")
    con.execute("INSERT INTO municipio_ano VALUES (3550308, 2014, 400, 'IBGE', NULL, NULL)")
    transformar(con, FONTES_CSV)
    br = con.execute(
        "SELECT motos_por_mil, parcial, fonte_frota FROM gold_pais_ano "
        "WHERE iso3 = 'BRA' AND ano = 2014 AND fonte_frota = 'Senatran'"
    ).fetchone()
    assert br == (pytest.approx(15.0), False, 'Senatran')
    assert con.execute("SELECT count(*) FROM gold_municipio_ano WHERE codigo_ibge IS NULL").fetchone()[0] == 0


def test_pais_ao_chave_unica_e_itf_mantido_ao_lado_de_senatran():
    con = duckdb.connect()
    _montar(con)
    _inserir_frota(con, _frota(2014, 12, motocicleta=1, motoneta=1, total=2))
    con.execute("INSERT INTO municipio_ano VALUES (2611606, 2014, 1000, 'IBGE', NULL, NULL)")
    con.execute("INSERT INTO pais_ano VALUES ('BRA', 'Brasil', true, 'emergente', 2014,"
                " 115.09, '', 273.7, '', NULL, NULL, NULL, NULL, 'ITF')")
    transformar(con, FONTES_CSV)
    linhas = con.execute(
        "SELECT fonte_frota, motos_por_mil, carros_por_mil FROM gold_pais_ano "
        "WHERE iso3 = 'BRA' AND ano = 2014 ORDER BY fonte_frota"
    ).fetchall()
    assert linhas == [('ITF', pytest.approx(115.09), pytest.approx(273.7)),
                      ('Senatran', pytest.approx(2.0), pytest.approx(0.0))]


def test_pais_ao_chave_duplicada_da_erro():
    con = duckdb.connect()
    _montar(con)
    _inserir_frota(con, _frota(2014, 12, motocicleta=1, motoneta=1, total=2))
    con.execute("INSERT INTO municipio_ano VALUES (2611606, 2014, 1000, 'IBGE', NULL, NULL)")
    con.executemany("INSERT INTO pais_ano VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [('BRA', 'Brasil', True, 'emergente', 2014, 115.09, '', 273.7, '',
                      None, None, None, None, 'ITF')] * 2)
    with pytest.raises(duckdb.Error):
        transformar(con, FONTES_CSV)


def test_dim_municipio_regiao_pelo_primeiro_digito():
    con = duckdb.connect()
    _montar(con)
    con.execute("INSERT INTO ref_municipio_ibge VALUES (2611606, 'RECIFE', 'PE')")
    con.execute("INSERT INTO ref_municipio_ibge VALUES (3550308, 'SAO PAULO', 'SP')")
    transformar(con, FONTES_CSV)
    regioes = con.execute("SELECT codigo_ibge, regiao FROM dim_municipio ORDER BY codigo_ibge").fetchall()
    assert (2611606, 'Nordeste') in regioes
    assert (3550308, 'Sudeste') in regioes


def test_dim_fonte_quatro_linhas():
    con = duckdb.connect()
    _montar(con)
    transformar(con, FONTES_CSV)
    fontes = con.execute("SELECT fonte, licenca FROM dim_fonte ORDER BY fonte").fetchall()
    assert fontes == [
        ('Banco Mundial', 'CC BY 4.0'),
        ('IBGE', 'uso com citação da fonte'),
        ('ITF/OCDE', 'uso com referência à fonte'),
        ('Senatran', 'domínio público'),
    ]


def test_dim_municipio_com_centroide_do_ibge():
    con = duckdb.connect()
    _montar(con)
    con.execute("INSERT INTO ref_municipio_ibge VALUES (2611606, 'RECIFE', 'PE')")
    con.execute("INSERT INTO ref_municipio_ibge VALUES (9999999, 'SEM MALHA', 'PE')")
    transformar(con, FONTES_CSV)
    linhas = {c: (la, lo) for c, la, lo in con.execute(
        "SELECT codigo_ibge, latitude, longitude FROM dim_municipio").fetchall()}
    lat, lon = linhas[2611606]
    assert -8.2 < lat < -7.9 and -35.1 < lon < -34.8  # Recife, e não latitude e longitude trocadas
    assert linhas[9999999] == (None, None)  # município sem malha fica no modelo, fora do mapa
