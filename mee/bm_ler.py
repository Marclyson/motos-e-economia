"""Baixa indicadores do Banco Mundial e grava bronze_bm."""

import datetime as dt
import json
import urllib.request
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
BRONZE = RAIZ / "dados" / "bronze" / "bm"
BANCO = RAIZ / "dados" / "mee.duckdb"
USER_AGENT = "Mozilla/5.0 (estudo com dados abertos)"
TEMPO_LIMITE = 300

INDICADORES = (
    ("pib_ppc", "NY.GDP.PCAP.PP.KD"),
    ("populacao", "SP.POP.TOTL"),
    ("urbanizacao", "SP.URB.TOTL.IN.ZS"),
    ("densidade", "EN.POP.DNST"),
)

URL_BASE = "https://api.worldbank.org/v2/country/all/indicator/{indicador}"


def ler_bm(resposta, indicador):
    """(iso3, ano, indicador, valor) de uma resposta do Banco Mundial; ignora iso3 vazio."""
    if isinstance(resposta, (bytes, bytearray, str)):
        resposta = json.loads(resposta.decode("utf-8") if isinstance(resposta, (bytes, bytearray)) else resposta)
    try:
        _meta, itens = resposta
    except (TypeError, ValueError) as e:
        raise ValueError(f"resposta do Banco Mundial inesperada: {resposta!r}") from e
    resultado = []
    for item in itens:
        iso3 = (item.get("countryiso3code") or "").strip()
        if not iso3:
            continue
        valor = item.get("value")
        resultado.append((iso3, int(item["date"]), indicador, None if valor is None else float(valor)))
    return resultado


def _buscar_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as r:
        return r.read()


def baixar_bm(indicador, buscar=None):
    """Todos os valores de um indicador, juntando as páginas do Banco Mundial."""
    if buscar is None:
        buscar = _buscar_url
    tudo = []
    pagina = 1
    while True:
        url = URL_BASE.format(indicador=indicador) + f"?format=json&date=1990:2025&per_page=20000&page={pagina}"
        cru = buscar(url)
        resposta = json.loads(cru.decode("utf-8")) if isinstance(cru, (bytes, bytearray)) else json.loads(cru)
        tudo.extend(ler_bm(resposta, indicador))
        paginas = int(resposta[0].get("pages", 1))
        if pagina >= paginas:
            break
        pagina += 1
    return tudo


def gravar(con, bm):
    agora = dt.datetime.now().replace(microsecond=0)
    con.execute(
        "CREATE OR REPLACE TABLE bronze_bm "
        "(iso3 VARCHAR, ano INTEGER, indicador VARCHAR, valor DOUBLE, _data_extracao TIMESTAMP)"
    )
    con.executemany(
        "INSERT INTO bronze_bm VALUES (?, ?, ?, ?, ?)",
        [[iso3, ano, indicador, valor, agora] for iso3, ano, indicador, valor in bm],
    )


def main():
    hoje = dt.date.today().strftime("%Y-%m-%d")
    pasta = BRONZE / hoje
    pasta.mkdir(parents=True, exist_ok=True)
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    todos = []
    with duckdb.connect(str(BANCO)) as con:
        for nome, indicador in INDICADORES:
            valores = baixar_bm(indicador)
            (pasta / f"{indicador}.json").write_bytes(
                json.dumps([{"page": 1, "pages": 1}, valores], ensure_ascii=False, indent=2).encode("utf-8")
            )
            todos.extend(valores)
        gravar(con, todos)
        n = con.execute("SELECT count(*) FROM bronze_bm").fetchone()[0]
        indicadores = con.execute("SELECT DISTINCT indicador FROM bronze_bm ORDER BY 1").fetchall()
        print(f"bronze_bm: {n} valores")
        for (indicador,) in indicadores:
            print(f"  {indicador}: {con.execute('SELECT count(*) FROM bronze_bm WHERE indicador = ?', [indicador]).fetchone()[0]}")
    return 0


if __name__ == "__main__":
    main()
