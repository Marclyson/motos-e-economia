"""Baixa população e PIB dos municípios do IBGE (SIDRA) e monta a silver municipio_ano."""

import datetime as dt
import json
import math
import urllib.error
import urllib.request
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
BRONZE = RAIZ / "dados" / "bronze" / "ibge"
BANCO = RAIZ / "dados" / "mee.duckdb"
SQL_SILVER = RAIZ / "sql" / "silver_municipio_ano.sql"
USER_AGENT = "Mozilla/5.0 (estudo com dados abertos)"
TEMPO_LIMITE = 300

FONTES = (
    ("populacao_estimada", "https://apisidra.ibge.gov.br/values/t/6579/n6/all/v/9324/p/all", "9324"),
    ("censo", "https://apisidra.ibge.gov.br/values/t/4709/n6/all/v/93/p/all", "93"),
    ("pib", "https://apisidra.ibge.gov.br/values/t/5938/n6/all/v/37/p/all", "37"),
)


def _valor(v):
    if v is None:
        return None
    s = str(v).strip()
    try:
        return int(s)
    except ValueError:
        try:
            return int(float(s))
        except ValueError:
            return None


def ler_sidra(linhas, variavel):
    """Devolve (codigo_ibge, ano, valor) de cada linha; None quando o IBGE não publicou o valor."""
    if not linhas:
        raise ValueError("resposta sem linhas")
    cabecalho = linhas[0]
    for chave in ("D1C", "D3C", "V"):
        if chave not in cabecalho:
            raise ValueError(f"cabeçalho sem {chave}: {sorted(cabecalho)[:6]}")
    resultado = []
    for linha in linhas[1:]:
        if str(linha.get("D2C")) != str(variavel):
            raise ValueError(f"D2C {linha.get('D2C')!r} diferente de {variavel!r}")
        if linha.get("D1C") is None or linha.get("D3C") is None:
            raise ValueError(f"linha sem município ou ano: {linha}")
        resultado.append((int(linha["D1C"]), int(linha["D3C"]), _valor(linha.get("V"))))
    return resultado


def populacao(estimada, censo):
    """{(codigo_ibge, ano): (populacao, fonte)}; 2022 do censo, 2023 interpolada, os demais da estimativa."""
    est = {}
    for codigo, ano, valor in estimada:
        if valor is None:
            continue
        est[(codigo, ano)] = valor
    cen = {}
    for codigo, ano, valor in censo:
        if valor is None:
            continue
        cen[(codigo, ano)] = valor
    resultado = {}
    for (codigo, ano), valor in cen.items():
        if ano == 2022:
            resultado[(codigo, ano)] = (valor, "censo")
    for (codigo, ano), valor in est.items():
        if ano in (2022, 2023):
            continue
        resultado[(codigo, ano)] = (valor, "estimativa")
    for codigo in {c for c, a in cen if a == 2022} | {c for c, a in est if a == 2024}:
        p2022 = cen.get((codigo, 2022))
        p2024 = est.get((codigo, 2024))
        if p2022 is not None and p2024 is not None:
            resultado[(codigo, 2023)] = (round(math.sqrt(p2022 * p2024)), "interpolada")
    return resultado


def gravar(con, estimada, censo, pib):
    agora = dt.datetime.now().replace(microsecond=0)
    for tabela in ("bronze_ibge_populacao_estimada", "bronze_ibge_censo", "bronze_ibge_pib"):
        con.execute(
            f"CREATE OR REPLACE TABLE {tabela} "
            "(codigo_ibge INTEGER, ano INTEGER, valor BIGINT, _data_extracao TIMESTAMP)"
        )
    con.execute(
        "CREATE OR REPLACE TABLE ibge_populacao "
        "(codigo_ibge INTEGER, ano INTEGER, populacao BIGINT, fonte VARCHAR)"
    )
    for tabela, linhas in (
        ("bronze_ibge_populacao_estimada", estimada),
        ("bronze_ibge_censo", censo),
        ("bronze_ibge_pib", pib),
    ):
        con.executemany(
            f"INSERT INTO {tabela} VALUES (?, ?, ?, ?)",
            [[c, a, v, agora] for c, a, v in linhas],
        )
    pop = populacao(estimada, censo)
    con.executemany(
        "INSERT INTO ibge_populacao VALUES (?, ?, ?, ?)",
        [[c, a, p, f] for (c, a), (p, f) in pop.items()],
    )
    con.execute(SQL_SILVER.read_text(encoding="utf-8"))


def _requisicao(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as r:
        return r.read()


def _partes(url):
    try:
        return [_requisicao(url)]
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", "replace")
        if e.code != 400 or "excedeu o limite" not in corpo:
            raise
        base = url.rsplit("/p/", 1)[0]
        partes = []
        for inicio in range(2001, 2027, 16):
            fim = min(inicio + 15, 2026)
            partes.append(_requisicao(f"{base}/p/{inicio}-{fim}"))
        return partes


def _juntar(partes):
    if len(partes) == 1:
        return partes[0]
    lista = [json.loads(p.decode("utf-8")) for p in partes]
    linhas = lista[0] + [r for l in lista[1:] for r in l[1:]]
    return json.dumps(linhas, ensure_ascii=False, indent=2).encode("utf-8")


def main():
    hoje = dt.date.today().strftime("%Y-%m-%d")
    pasta = BRONZE / hoje
    pasta.mkdir(parents=True, exist_ok=True)
    extraidos = {}
    nulos = 0
    for nome, url, variavel in FONTES:
        cru = _juntar(_partes(url))
        (pasta / f"{nome}.json").write_bytes(cru)
        tuplas = ler_sidra(json.loads(cru.decode("utf-8")), variavel)
        nulos += sum(1 for t in tuplas if t[2] is None)
        extraidos[nome] = tuplas
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(BANCO)) as con:
        gravar(con, extraidos["populacao_estimada"], extraidos["censo"], extraidos["pib"])
        municipios = con.execute("SELECT count(DISTINCT codigo_ibge) FROM municipio_ano").fetchone()[0]
        anos = con.execute("SELECT count(DISTINCT ano) FROM municipio_ano").fetchone()[0]
        print(f"municipio_ano: {municipios} municípios, {anos} anos, {nulos} valores None")
    return 0


if __name__ == "__main__":
    main()
