"""Lê os arquivos da Senatran (zip, rar, xls, xlsx), confere cada planilha e grava a frota no bronze."""

import argparse
import csv
import datetime as dt
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import duckdb
from python_calamine import CalamineWorkbook

RAIZ = Path(__file__).resolve().parents[1]
ARQUIVOS = RAIZ / "referencias" / "senatran_arquivos.csv"
BRONZE = RAIZ / "dados" / "bronze" / "senatran"
TMP = RAIZ / "dados" / "tmp"
BANCO = RAIZ / "dados" / "mee.duckdb"
USER_AGENT = "Mozilla/5.0 (estudo com dados abertos)"
PAUSAS = (5, 15)  # segundos de espera antes da segunda e da terceira tentativa de baixar

COLUNAS = [
    "UF", "MUNICIPIO", "TOTAL", "AUTOMOVEL", "BONDE", "CAMINHAO", "CAMINHAO TRATOR", "CAMINHONETE",
    "CAMIONETA", "CHASSI PLATAF", "CICLOMOTOR", "MICRO-ONIBUS", "MOTOCICLETA", "MOTONETA", "ONIBUS",
    "QUADRICICLO", "REBOQUE", "SEMI-REBOQUE", "SIDE-CAR", "OUTROS", "TRATOR ESTEI", "TRATOR RODAS",
    "TRICICLO", "UTILITARIO",
]
CHAVES = [c.lower().replace(" ", "_").replace("-", "_") for c in COLUNAS]
NUMERICAS = CHAVES[2:]
PLANILHAS = (".xls", ".xlsx")


def achar_bsdtar():
    """bsdtar da libarchive abre RAR v4. O tar do Git Bash (GNU) não abre, por isso não serve qualquer 'tar'."""
    achado = shutil.which("bsdtar")
    if achado:
        return achado
    windows = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"
    if os.name == "nt" and windows.exists():
        return str(windows)
    raise RuntimeError("instale o bsdtar (pacote libarchive-tools) para abrir os .rar da Senatran")


def nome_seguro(nome):
    if ".." in nome.replace("\\", "/").split("/") or nome.startswith(("/", "\\")) or ":" in nome:
        raise ValueError(f"nome de arquivo inseguro dentro do pacote: {nome!r}")
    return nome


def _uma_planilha(nomes, origem):
    planilhas = [n for n in nomes if n.lower().endswith(PLANILHAS)]
    if len(planilhas) != 1:
        raise ValueError(f"{origem}: esperava uma planilha dentro do pacote, achei {planilhas}")
    return planilhas[0]


def extrair(caminho, pasta):
    """Devolve o caminho da planilha: a própria, ou a que está dentro do zip ou do rar."""
    caminho, pasta = Path(caminho), Path(pasta)
    sufixo = caminho.suffix.lower()
    if sufixo in PLANILHAS:
        return caminho
    if sufixo == ".zip":
        with zipfile.ZipFile(caminho) as z:
            for n in z.namelist():
                nome_seguro(n)
            nome = _uma_planilha(z.namelist(), caminho.name)
            z.extract(nome, pasta)
        return pasta / nome
    if sufixo == ".rar":
        bsdtar = achar_bsdtar()
        lista = subprocess.run([bsdtar, "-tf", str(caminho)], capture_output=True, text=True, check=True)
        nomes = [nome_seguro(n.strip()) for n in lista.stdout.splitlines() if n.strip()]
        nome = _uma_planilha(nomes, caminho.name)
        subprocess.run([bsdtar, "-xf", str(caminho), "-C", str(pasta)], check=True, capture_output=True)
        return pasta / nome
    raise ValueError(f"formato não esperado: {caminho.name}")


def ler_linhas(caminho):
    """Linhas da última aba (as de 2013 a 2015 têm antes uma aba Glossário)."""
    wb = CalamineWorkbook.from_path(str(caminho))
    return wb.get_sheet_by_name(wb.sheet_names[-1]).to_python()


def _inteiro(valor, linha, coluna, origem):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor != int(valor):
        raise ValueError(f"{origem}: linha {linha}, coluna {coluna}: esperava número, achei {valor!r}")
    return int(valor)


def _cabecalho(linha):
    return [str(c).strip().upper() for c in linha[: len(COLUNAS)]]


def validar(linhas, origem):
    """Confere o layout e o total do Brasil. Devolve (total_brasil, registros).

    Linha 1: total do Brasil; linha 2: cabeçalho; linha 3: o cabeçalho repetido, que falta em alguns meses
    (jan/2015). Quando a linha 3 não é cabeçalho, ela já é o primeiro município."""
    achado = _cabecalho(linhas[2])
    for i, (esperado, valor) in enumerate(zip(COLUNAS, achado + [""] * len(COLUNAS))):
        if valor != esperado:
            raise ValueError(f"{origem}: linha 2, coluna {i}: esperava {esperado}, achei {valor!r}")
    inicio = 4 if _cabecalho(linhas[3]) == COLUNAS else 3
    total_brasil = _inteiro(linhas[1][2], 1, "TOTAL", origem)
    registros = []
    for n, linha in enumerate(linhas[inicio:], start=inicio):
        uf = str(linha[0]).strip()
        if len(uf) != 2:
            continue
        r = {"uf": uf, "municipio": str(linha[1]).strip()}
        for i, chave in enumerate(NUMERICAS, start=2):
            r[chave] = _inteiro(linha[i], n, COLUNAS[i], origem)
        registros.append(r)
    soma = sum(r["total"] for r in registros)
    if soma != total_brasil:
        raise ValueError(f"{origem}: soma dos municípios {soma} diferente do total do Brasil {total_brasil}")
    return total_brasil, registros


def gravar_bronze(con, ano, mes, arquivo, url, hash_arquivo, registros):
    numericas = ", ".join(f"{c} BIGINT" for c in NUMERICAS)
    con.execute(
        f"CREATE TABLE IF NOT EXISTS bronze_senatran_frota (ano INTEGER, mes INTEGER, uf VARCHAR, "
        f"municipio VARCHAR, {numericas}, _arquivo VARCHAR, _url VARCHAR, _hash VARCHAR, "
        f"_data_extracao TIMESTAMP)"
    )
    ja = con.execute(
        "SELECT count(*) FROM bronze_senatran_frota WHERE ano = ? AND mes = ? AND _hash = ?",
        [ano, mes, hash_arquivo],
    ).fetchone()[0]
    if ja:
        return 0
    agora = dt.datetime.now().replace(microsecond=0)
    colunas = ["ano", "mes", *CHAVES, "_arquivo", "_url", "_hash", "_data_extracao"]
    linhas = [[ano, mes, *[r[c] for c in CHAVES], arquivo, url, hash_arquivo, agora] for r in registros]
    marcas = ", ".join("?" for _ in colunas)
    con.executemany(f"INSERT INTO bronze_senatran_frota ({', '.join(colunas)}) VALUES ({marcas})", linhas)
    return len(linhas)


def baixar(url, destino):
    """Baixa com até três tentativas: o gov.br às vezes não responde. Erro 4xx não adianta repetir."""
    if destino.exists():
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    parcial = destino.with_suffix(destino.suffix + ".parcial")
    for pausa in (*PAUSAS, None):
        try:
            with urllib.request.urlopen(req, timeout=180) as r, open(parcial, "wb") as f:
                shutil.copyfileobj(r, f)
            break
        except OSError as e:  # URLError, HTTPError, tempo esgotado e conexão perdida
            definitivo = isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429
            if pausa is None or definitivo:
                raise
            print(f"{destino.name}: {e}; nova tentativa em {pausa} s")
            time.sleep(pausa)
    parcial.replace(destino)
    return destino


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--meses", help="só estes meses, ex.: 2013-01,2026-10")
    a = ap.parse_args(argv)
    escolhidos = {m.strip() for m in a.meses.split(",")} if a.meses else None
    with open(ARQUIVOS, encoding="utf-8") as f:
        arquivos = list(csv.DictReader(f))
    if escolhidos:
        arquivos = [r for r in arquivos if f"{int(r['ano'])}-{int(r['mes']):02d}" in escolhidos]
    TMP.mkdir(parents=True, exist_ok=True)
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    falhas = []
    with duckdb.connect(str(BANCO)) as con:
        for r in arquivos:
            ano, mes = int(r["ano"]), int(r["mes"])
            try:
                caminho = baixar(r["url"], BRONZE / str(ano) / r["arquivo"])
                with tempfile.TemporaryDirectory(dir=TMP) as pasta:
                    planilha = extrair(caminho, pasta)
                    total, registros = validar(ler_linhas(planilha), r["arquivo"])
            except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, subprocess.CalledProcessError) as e:
                # um mês com problema não impede os outros; o resumo diz qual
                falhas.append(f"{ano}-{mes:02d}: {e}")
                print(f"{ano}-{mes:02d}: FALHOU: {e}")
                continue
            gravadas = gravar_bronze(con, ano, mes, r["arquivo"], r["url"], sha256(caminho), registros)
            situacao = f"novo ({gravadas} linhas)" if gravadas else "já estava"
            print(f"{ano}-{mes:02d}: {len(registros)} municípios, total {total}, {situacao}")
    if falhas:
        print(f"\n{len(falhas)} mês(es) com falha:\n" + "\n".join(falhas))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
