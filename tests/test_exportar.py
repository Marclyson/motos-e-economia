import shutil
import uuid
from pathlib import Path

import duckdb
import pytest

from mee.exportar import TABELAS, exportar

RAIZ = Path(__file__).resolve().parents[1]
TMP = RAIZ / "dados" / "tmp"

# Coluna(s) de ORDER BY de cada tabela (conferidos com DESCRIBE nas reais).
COLUNAS = {
    "gold_frota_municipio_mes": ["ano", "mes", "uf", "municipio"],
    "gold_municipio_ano": ["ano", "codigo_ibge"],
    "gold_pais_ano": ["iso3", "ano", "fonte_frota"],
    "dim_municipio": ["codigo_ibge"],
    "dim_pais": ["iso3"],
    "dim_tipo_veiculo": ["tipo_veiculo"],
    "dim_fonte": ["fonte"],
    "resultado_testes": ["hipotese", "rotulo", "teste"],
    "amostra_h1": ["iso3"],
    "curva_ajustada": ["pib_ppc"],
}

TIPOS = {
    "ano": "INTEGER",
    "mes": "INTEGER",
    "uf": "VARCHAR",
    "municipio": "VARCHAR",
    "codigo_ibge": "INTEGER",
    "iso3": "VARCHAR",
    "fonte_frota": "VARCHAR",
    "tipo_veiculo": "VARCHAR",
    "fonte": "VARCHAR",
    "hipotese": "VARCHAR",
    "rotulo": "VARCHAR",
    "teste": "VARCHAR",
    "pib_ppc": "DOUBLE",
}

# Duas tabelas com dados pequenos; as demais ficam vazias com a coluna da ordem.
DADOS = {
    "dim_municipio": [(1111111,), (2222222,)],
    "gold_municipio_ano": [(2022, 1111111), (2021, 2222222)],
}


def _criar_banco(con):
    for tabela, colunas in COLUNAS.items():
        col_def = ", ".join(f"{c} {TIPOS[c]}" for c in colunas)
        con.execute(f"CREATE TABLE {tabela} ({col_def})")
    for tabela, linhas in DADOS.items():
        colunas = COLUNAS[tabela]
        marcas = ", ".join("?" for _ in colunas)
        con.executemany(
            f"INSERT INTO {tabela} VALUES ({marcas})", [tuple(l) for l in linhas]
        )


def _esperado_linhas() -> dict:
    return {tabela: len(DADOS.get(tabela, [])) for tabela in TABELAS}


def test_exportar_grava_parquets_ordenados():
    pasta = TMP / f"exportar-{uuid.uuid4().hex}"
    pasta.mkdir(parents=True)
    try:
        con = duckdb.connect()
        _criar_banco(con)
        linhas = exportar(con, pasta)
        assert linhas == _esperado_linhas()
        for tabela in TABELAS:
            arquivo = pasta / f"{tabela}.parquet"
            assert arquivo.exists(), tabela
            cols = ", ".join(COLUNAS[tabela])
            lidas = con.execute(
                f"SELECT {cols} FROM read_parquet('{arquivo.as_posix()}')"
            ).fetchall()
            assert len(lidas) == linhas[tabela], tabela
            # o arquivo vem gravado ordenado pela coluna(s) de ordem
            assert lidas == sorted(lidas), tabela
            esperadas = con.execute(
                f"SELECT {cols} FROM {tabela} ORDER BY {cols}"
            ).fetchall()
            assert lidas == esperadas, tabela
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def test_exportar_tabela_ausente_erra_com_o_nome():
    con = duckdb.connect()
    with pytest.raises(ValueError, match="gold_frota_municipio_mes"):
        exportar(con, TMP / "nao-usado")
