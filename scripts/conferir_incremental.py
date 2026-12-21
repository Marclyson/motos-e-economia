"""Conferência de carga incremental da Senatran.

Roda da raiz: python scripts/conferir_incremental.py

Cria um banco temporario em dados/tmp/incremental-<aleatorio>/mee.duckdb e,
para 2015-04 (rar) e 2026-10 (xlsx) de referencias/senatran_arquivos.csv, baixa,
extrai, valida e grava no bronze; depois roda montar_silver. Repete a carga dos
dois meses e o montar_silver uma segunda vez. Confere que a segunda carga grava 0
linhas nos dois meses, que as contagens de bronze_senatran_frota e de
frota_municipio_mes sao iguais nas duas rodadas e que a assinatura md5 de
frota_municipio_mes tambem e igual. Imprime "carga incremental: ok" e sai com 0,
ou diz o que mudou e sai com 1. Apaga a pasta temporaria no fim (finally).
"""

import csv
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import duckdb

from mee.municipios import ler_excecoes, ler_ibge, montar_silver
from mee.senatran_ler import (
    ARQUIVOS,
    baixar,
    extrair,
    gravar_bronze,
    ler_linhas,
    sha256,
    validar,
)

MESES = [(2015, 4), (2026, 10)]

ASSINATURA_SQL = (
    "SELECT md5(string_agg("
    "concat_ws('|', codigo_ibge, uf, municipio_senatran, ano, mes, "
    "total, motocicleta, motoneta), '' "
    "ORDER BY ano, mes, uf, municipio_senatran)) "
    "FROM frota_municipio_mes"
)


def _linha_arquivo(ano: int, mes: int) -> dict:
    with open(ARQUIVOS, encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            if int(linha["ano"]) == ano and int(linha["mes"]) == mes:
                return linha
    raise ValueError(f"mes {ano}-{mes:02d} nao encontrado em {ARQUIVOS}")


def _carregar_mes(con, ano: int, mes: int, pasta_tmp: Path) -> tuple[int, int]:
    """Baixa, extrai, valida e grava um mes; devolve (linhas gravadas, municipios)."""
    referencia = _linha_arquivo(ano, mes)
    caminho = baixar(referencia["url"], pasta_tmp / referencia["arquivo"])
    with tempfile.TemporaryDirectory(dir=pasta_tmp) as pasta:
        planilha = extrair(caminho, pasta)
        _total, registros = validar(ler_linhas(planilha), referencia["arquivo"])
    gravadas = gravar_bronze(
        con,
        ano,
        mes,
        referencia["arquivo"],
        referencia["url"],
        sha256(caminho),
        registros,
    )
    return gravadas, len(registros)


def _contagens(con) -> tuple[int, int, str]:
    bronze = con.execute("SELECT count(*) FROM bronze_senatran_frota").fetchone()[0]
    frota = con.execute("SELECT count(*) FROM frota_municipio_mes").fetchone()[0]
    assinatura = con.execute(ASSINATURA_SQL).fetchone()[0]
    return bronze, frota, assinatura


def main() -> int:
    tmp = RAIZ / "dados" / "tmp" / f"incremental-{uuid.uuid4().hex}"
    tmp.mkdir(parents=True)
    try:
        with duckdb.connect(str(tmp / "mee.duckdb")) as con:
            ibge = ler_ibge()
            excecoes = ler_excecoes()

            rodada1 = [_carregar_mes(con, a, m, tmp) for a, m in MESES]
            montar_silver(con, ibge, excecoes)
            b1, f1, s1 = _contagens(con)

            rodada2 = [_carregar_mes(con, a, m, tmp) for a, m in MESES]
            montar_silver(con, ibge, excecoes)
            b2, f2, s2 = _contagens(con)

        problemas = []
        for (ano, mes), (g1, _), (g2, _) in zip(MESES, rodada1, rodada2):
            if g2 != 0:
                problemas.append(
                    f"{ano}-{mes:02d}: segunda carga gravou {g2} linhas (esperava 0)"
                )
        if b1 != b2:
            problemas.append(f"bronze_senatran_frota: {b1} (1a) vs {b2} (2a)")
        if f1 != f2:
            problemas.append(f"frota_municipio_mes: {f1} (1a) vs {f2} (2a)")
        if s1 != s2:
            problemas.append(f"assinatura frota_municipio_mes: {s1} (1a) vs {s2} (2a)")

        for (ano, mes), (gravadas, registros) in zip(MESES, rodada1):
            print(f"{ano}-{mes:02d}: {registros} municipios, {gravadas} gravadas (1a carga)")
        for (ano, mes), (gravadas, registros) in zip(MESES, rodada2):
            print(f"{ano}-{mes:02d}: {registros} municipios, {gravadas} gravadas (2a carga)")
        print(f"bronze_senatran_frota: {b1} (1a) / {b2} (2a)")
        print(f"frota_municipio_mes: {f1} (1a) / {f2} (2a)")
        print(f"assinatura: {s1} (1a) / {s2} (2a)")

        if problemas:
            print("carga incremental: FALHOU")
            for problema in problemas:
                print(" -", problema)
            return 1
        print("carga incremental: ok")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
