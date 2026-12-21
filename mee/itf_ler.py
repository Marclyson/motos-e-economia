"""Lê motos e carros por mil habitantes do ITF/OCDE e monta a silver pais_ano."""

import csv
import datetime as dt
import io
import urllib.request
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
BRONZE = RAIZ / "dados" / "bronze" / "itf"
BANCO = RAIZ / "dados" / "mee.duckdb"
PAISES = RAIZ / "referencias" / "paises.csv"
SQL_SILVER = RAIZ / "sql" / "silver_pais_ano.sql"
USER_AGENT = "Mozilla/5.0 (estudo com dados abertos)"
TEMPO_LIMITE = 300

URL_ITF = (
    "https://sdmx.oecd.org/public/rest/data/OECD.ITF,DSD_INDICATORS@DF_EQUIPMENT,1.0/"
    ".A.VEHICLES.10P3HB.ROAD.2WHEELERS+CARS..?"
    "dimensionAtObservation=AllDimensions&format=csv"
)

COLUNAS = ("REF_AREA", "UNIT_MEASURE", "VEHICLE_TYPE", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS")
TIPOS = {"2WHEELERS": "motos", "CARS": "carros"}


def ler_itf(texto_csv):
    """(iso3, ano, tipo, valor, status) de cada linha; UNIT_MEASURE tem de ser 10P3HB."""
    reader = csv.DictReader(io.StringIO(texto_csv))
    colunas = reader.fieldnames or []
    faltando = [c for c in COLUNAS if c not in colunas]
    if faltando:
        raise ValueError(f"coluna(s) ausente(s): {faltando}")
    resultado = []
    for linha in reader:
        if linha["UNIT_MEASURE"] != "10P3HB":
            raise ValueError(f"UNIT_MEASURE inesperado: {linha['UNIT_MEASURE']!r}")
        tipo = TIPOS.get(linha["VEHICLE_TYPE"])
        if tipo is None:
            continue
        resultado.append(
            (
                linha["REF_AREA"],
                int(linha["TIME_PERIOD"]),
                tipo,
                float(linha["OBS_VALUE"]),
                linha["OBS_STATUS"] or "",
            )
        )
    return resultado


def _buscar_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as r:
        return r.read().decode("utf-8-sig")


def baixar_itf():
    return _buscar_url(URL_ITF)


def ler_paises(caminho=PAISES):
    with open(caminho, encoding="utf-8") as f:
        return [
            (linha["iso3"], linha["nome"], linha["destacado"], linha["grupo"])
            for linha in csv.DictReader(f)
        ]


def gravar(con, itf, bm, paises):
    paises_por_iso3 = {iso3: (nome, dest, grupo) for iso3, nome, dest, grupo in paises}
    faltando = sorted({iso3 for iso3, _a, _t, _v, _s in itf if iso3 not in paises_por_iso3})
    if faltando:
        raise ValueError(f"iso3 do ITF ausente de paises.csv: {faltando}")
    agora = dt.datetime.now().replace(microsecond=0)
    con.execute(
        "CREATE OR REPLACE TABLE bronze_itf "
        "(iso3 VARCHAR, ano INTEGER, tipo VARCHAR, valor DOUBLE, status VARCHAR, _data_extracao TIMESTAMP)"
    )
    con.execute(
        "CREATE OR REPLACE TABLE bronze_bm "
        "(iso3 VARCHAR, ano INTEGER, indicador VARCHAR, valor DOUBLE, _data_extracao TIMESTAMP)"
    )
    con.execute(
        "CREATE OR REPLACE TABLE ref_pais "
        "(iso3 VARCHAR, nome VARCHAR, destacado BOOLEAN, grupo VARCHAR)"
    )
    con.executemany(
        "INSERT INTO bronze_itf VALUES (?, ?, ?, ?, ?, ?)",
        [[iso3, ano, tipo, valor, status, agora] for iso3, ano, tipo, valor, status in itf],
    )
    con.executemany(
        "INSERT INTO bronze_bm VALUES (?, ?, ?, ?, ?)",
        [[iso3, ano, indicador, valor, agora] for iso3, ano, indicador, valor in bm],
    )
    con.executemany(
        "INSERT INTO ref_pais VALUES (?, ?, ?, ?)",
        [
            [iso3, nome, dest.strip().lower() == "sim", grupo]
            for iso3, nome, dest, grupo in paises
        ],
    )
    con.execute(SQL_SILVER.read_text(encoding="utf-8"))


def main():
    hoje = dt.date.today().strftime("%Y-%m-%d")
    pasta = BRONZE / hoje
    pasta.mkdir(parents=True, exist_ok=True)
    texto = baixar_itf()
    (pasta / "itf.csv").write_text(texto, encoding="utf-8")
    itf = ler_itf(texto)
    paises = ler_paises()
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(BANCO)) as con:
        bm = [
            tuple(r)
            for r in con.execute("SELECT iso3, ano, indicador, valor FROM bronze_bm").fetchall()
        ]
        gravar(con, itf, bm, paises)
        paises_n = con.execute("SELECT count(DISTINCT iso3) FROM pais_ano").fetchone()[0]
        anos_n = con.execute("SELECT count(DISTINCT ano) FROM pais_ano").fetchone()[0]
        sem_pib = [
            r[0]
            for r in con.execute(
                "SELECT iso3 FROM pais_ano GROUP BY iso3 HAVING count(pib_ppc) = 0 ORDER BY iso3"
            ).fetchall()
        ]
        print(f"pais_ano: {paises_n} países, {anos_n} anos")
        print(f"sem nenhum pib_ppc: {sem_pib}")
    return 0


if __name__ == "__main__":
    main()
