"""Casa os municípios da Senatran com o código do IBGE e monta a silver frota_municipio_mes.

Nome igual (sem acento, maiúsculas, só letras) casa direto. O resto vem de referencias/municipios_excecoes.csv,
feita à mão: casar por semelhança de texto erra justo nos renomeados (Embu virou Embu das Artes).
Nome novo que não casa nem está nas exceções faz a carga parar, para entrar na tabela com revisão.
"""

import csv
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
IBGE_CSV = RAIZ / "referencias" / "municipios_ibge.csv"
EXCECOES_CSV = RAIZ / "referencias" / "municipios_excecoes.csv"
SQL_SILVER = RAIZ / "sql" / "silver_frota_municipio_mes.sql"
BANCO = RAIZ / "dados" / "mee.duckdb"
API_IBGE = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
CENTROIDES_CSV = RAIZ / "referencias" / "municipios_centroides.csv"
API_CENTROIDES = "https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR/metadados?intrarregiao=municipio"


def normalizar(nome):
    s = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z ]", " ", s)).strip()


def _uf(m):
    micro = m.get("microrregiao") or {}
    if micro:
        return micro["mesorregiao"]["UF"]["sigla"]
    return m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"]


def baixar_ibge():
    """Grava referencias/municipios_ibge.csv a partir da API de localidades do IBGE."""
    req = urllib.request.Request(API_IBGE, headers={"User-Agent": "Mozilla/5.0 (estudo com dados abertos)"})
    with urllib.request.urlopen(req, timeout=120) as r:
        dados = json.load(r)
    linhas = sorted((m["id"], m["nome"], _uf(m)) for m in dados)
    with open(IBGE_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["codigo_ibge", "nome", "uf"])
        w.writerows(linhas)
    return len(linhas)


def centroides(metadados):
    """Da lista de metadados das malhas do IBGE: [(codigo_ibge, latitude, longitude)] em ordem de código."""
    return sorted((int(m["id"]), float(m["centroide"]["latitude"]), float(m["centroide"]["longitude"]))
                  for m in metadados)


def baixar_centroides():
    """Grava referencias/municipios_centroides.csv (centroide de cada município, API de malhas do IBGE),
    usado no mapa de pontos do painel."""
    req = urllib.request.Request(API_CENTROIDES, headers={"User-Agent": "Mozilla/5.0 (estudo com dados abertos)"})
    with urllib.request.urlopen(req, timeout=120) as r:
        linhas = centroides(json.load(r))
    with open(CENTROIDES_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["codigo_ibge", "latitude", "longitude"])
        w.writerows(linhas)
    return len(linhas)


def ler_ibge():
    with open(IBGE_CSV, encoding="utf-8") as f:
        return [(int(r["codigo_ibge"]), r["nome"], r["uf"]) for r in csv.DictReader(f)]


def ler_excecoes():
    with open(EXCECOES_CSV, encoding="utf-8") as f:
        return {(r["uf"], r["nome_senatran"]): (int(r["codigo_ibge"]) if r["codigo_ibge"] else None)
                for r in csv.DictReader(f)}


def mapa(pares, ibge, excecoes):
    """Para cada (uf, nome da Senatran): (codigo_ibge ou None, origem). Nome sem par levanta ValueError."""
    por_nome = {(uf, normalizar(nome)): codigo for codigo, nome, uf in ibge}
    codigos = {codigo for codigo, _, _ in ibge}
    saida, sem_par = {}, []
    for uf, nome in pares:
        if (uf, nome) in excecoes:
            codigo = excecoes[(uf, nome)]
            if codigo is not None and codigo not in codigos:
                raise ValueError(f"exceção {uf}/{nome} aponta para código inexistente no IBGE: {codigo}")
            saida[(uf, nome)] = (codigo, "excecao")
        elif (uf, normalizar(nome)) in por_nome:
            saida[(uf, nome)] = (por_nome[(uf, normalizar(nome))], "nome")
        else:
            sem_par.append(f"{uf}/{nome}")
    if sem_par:
        raise ValueError("município sem par no IBGE; revise e inclua em municipios_excecoes.csv: "
                         + ", ".join(sorted(sem_par)))
    return saida


def montar_silver(con, ibge=None, excecoes=None):
    ibge = ibge if ibge is not None else ler_ibge()
    excecoes = excecoes if excecoes is not None else ler_excecoes()
    pares = con.execute("SELECT DISTINCT uf, municipio FROM bronze_senatran_frota").fetchall()
    m = mapa(pares, ibge, excecoes)
    con.execute("CREATE OR REPLACE TABLE ref_municipio_ibge (codigo_ibge INTEGER, nome VARCHAR, uf VARCHAR)")
    con.executemany("INSERT INTO ref_municipio_ibge VALUES (?, ?, ?)", ibge)
    con.execute("CREATE OR REPLACE TABLE ref_municipio_senatran "
                "(uf VARCHAR, municipio VARCHAR, codigo_ibge INTEGER, origem VARCHAR)")
    con.executemany("INSERT INTO ref_municipio_senatran VALUES (?, ?, ?, ?)",
                    [(uf, nome, cod, origem) for (uf, nome), (cod, origem) in m.items()])
    con.execute(SQL_SILVER.read_text(encoding="utf-8"))
    repetidos = con.execute(
        "SELECT codigo_ibge, ano, mes, count(*) FROM frota_municipio_mes WHERE codigo_ibge IS NOT NULL "
        "GROUP BY ALL HAVING count(*) > 1 LIMIT 5"
    ).fetchall()
    if repetidos:
        raise ValueError(f"município do IBGE com mais de uma linha no mesmo mês: {repetidos}")
    return m


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--baixar-ibge" in argv or not IBGE_CSV.exists():
        print(f"IBGE: {baixar_ibge()} municípios em {IBGE_CSV.relative_to(RAIZ)}")
    if "--baixar-centroides" in argv or not CENTROIDES_CSV.exists():
        print(f"IBGE: {baixar_centroides()} centroides em {CENTROIDES_CSV.relative_to(RAIZ)}")
    with duckdb.connect(str(BANCO)) as con:
        m = montar_silver(con)
        por_origem = {}
        for cod, origem in m.values():
            chave = "sem município" if cod is None else origem
            por_origem[chave] = por_origem.get(chave, 0) + 1
        n, meses = con.execute("SELECT count(*), count(DISTINCT (ano, mes)) FROM frota_municipio_mes").fetchone()
        print(f"nomes da Senatran: {len(m)} {por_origem}; silver: {n} linhas em {meses} meses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
