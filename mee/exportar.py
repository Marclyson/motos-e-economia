"""Exporta as tabelas gold para Parquet.

exportar(con, pasta) grava cada tabela em <pasta>/<tabela>.parquet com
COPY (SELECT * FROM <tabela> ORDER BY <ordem>) TO '<arquivo>' (FORMAT parquet,
COMPRESSION zstd) e devolve {tabela: linhas}. Tabela ausente levanta ValueError
com o nome da tabela.

main() abre dados/mee.duckdb, exporta para gold/ e imprime linhas e tamanho de
cada arquivo.
"""

from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
BANCO = RAIZ / "dados" / "mee.duckdb"

# Tabela: colunas de ORDER BY (conferidos com DESCRIBE nas tabelas reais).
TABELAS = {
    "gold_frota_municipio_mes": "ano, mes, uf, municipio",
    "gold_municipio_ano": "ano, codigo_ibge",
    "gold_pais_ano": "iso3, ano, fonte_frota",
    "dim_municipio": "codigo_ibge",
    "dim_pais": "iso3",
    "dim_tipo_veiculo": "tipo_veiculo",
    "dim_fonte": "fonte",
    "resultado_testes": "hipotese, rotulo, teste",
    "amostra_h1": "iso3",
    "curva_ajustada": "pib_ppc",
}


def exportar(con, pasta) -> dict:
    """Exporta cada tabela gold para Parquet e devolve {tabela: linhas}."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    saida = {}
    for tabela, ordem in TABELAS.items():
        existe = con.execute(
            "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
            [tabela],
        ).fetchone()[0]
        if not existe:
            raise ValueError(tabela)
        arquivo = pasta / f"{tabela}.parquet"
        con.execute(
            f"COPY (SELECT * FROM {tabela} ORDER BY {ordem}) "
            f"TO '{arquivo.as_posix()}' (FORMAT parquet, COMPRESSION zstd)"
        )
        linhas = con.execute(f"SELECT count(*) FROM {tabela}").fetchone()[0]
        saida[tabela] = linhas
    return saida


def main() -> int:
    pasta = RAIZ / "gold"
    pasta.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(BANCO), read_only=True) as con:
        linhas = exportar(con, pasta)
    for tabela in TABELAS:
        arquivo = pasta / f"{tabela}.parquet"
        print(f"{tabela}: {linhas[tabela]} linhas, {arquivo.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
