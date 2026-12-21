"""Monta as tabelas da camada gold a partir da bronze.

transformar(con) roda em qualquer conexão DuckDB (banco em memória nos testes);
main() abre dados/mee.duckdb e imprime o número de linhas de cada tabela gold.
"""

from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
BANCO = RAIZ / "dados" / "mee.duckdb"
SQL_GOLD = RAIZ / "sql"
FONTES_CSV = RAIZ / "referencias" / "fontes.csv"


def transformar(con, fontes_csv: Path | None = None) -> list[Path]:
    """Executa os SQL de gold em ordem alfabética e retorna os arquivos executados."""
    fontes_csv = fontes_csv or FONTES_CSV
    arquivos = sorted(SQL_GOLD.glob("gold_*.sql"))
    for caminho in arquivos:
        sql = caminho.read_text(encoding="utf-8")
        parametros = [str(fontes_csv)] if caminho.name == "gold_7_dim_fonte.sql" else None
        for parte in [trecho.strip() for trecho in sql.split(";") if trecho.strip()]:
            if parametros is not None:
                con.execute(parte, parametros)
            else:
                con.execute(parte)
    return arquivos


def main() -> int:
    with duckdb.connect(str(BANCO)) as con:
        transformar(con)
        tabelas = [
            linha[0]
            for linha in con.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_name LIKE 'gold_%' OR table_name LIKE 'dim_%' "
                "ORDER BY table_name"
            ).fetchall()
        ]
        for tabela in tabelas:
            n = con.execute(f"SELECT count(*) FROM {tabela}").fetchone()[0]
            print(f"{tabela}: {n} linhas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
