"""Acha nas páginas anuais da Senatran o arquivo de frota por município e tipo de cada mês."""

import csv
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

RAIZ = Path(__file__).resolve().parents[1]
PAGINAS = RAIZ / "referencias" / "senatran_paginas.csv"
SAIDA = RAIZ / "referencias" / "senatran_arquivos.csv"
USER_AGENT = "Mozilla/5.0 (estudo com dados abertos)"
BASE = "https://www.gov.br"

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
EXTENSOES = re.compile(r"\.(xls|xlsx|zip|rar)$")
# Outros recortes da mesma página que também têm "munic" no nome.
RECUSAR = re.compile(
    r"cep|cor|combust|potenc|ano_?fab|anofab|especie|eixo|restric|marca|quantidade|anomodelo|fabr"
)


def normalizar(nome):
    return unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()


def links(html, base=BASE):
    return [urljoin(base, h) for h in re.findall(r'href="([^"]+)"', html)]


def mes_do_nome(nome):
    for i, m in enumerate(MESES, start=1):
        # "mar" não pode casar com "marca"; março sem cedilha vira "maro".
        if re.search(r"mar(?!ca)" if m == "mar" else m, nome):
            return i
    return None


def escolher(html, ano):
    """Um arquivo de município e tipo por mês: lista de (ano, mes, nome, url) ordenada por mês."""
    por_mes = {}
    for url in links(html):
        nome = normalizar(url.replace("/@@download/file", "").rstrip("/").split("/")[-1])
        if not EXTENSOES.search(nome) or "munic" not in nome:
            continue
        if "uf" in re.split(r"[-_]", nome) or RECUSAR.search(nome):
            continue
        mes = mes_do_nome(nome)
        if mes is None:
            continue
        atual = por_mes.get(mes)
        if atual and atual[0] != nome:
            raise ValueError(f"{ano}-{mes:02d}: dois arquivos de município: {atual[0]} e {nome}")
        por_mes[mes] = (nome, url)
    return [(ano, mes, nome, url) for mes, (nome, url) in sorted(por_mes.items())]


def baixar_texto(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def main():
    with open(PAGINAS, encoding="utf-8") as f:
        paginas = [(int(r["ano"]), r["url"]) for r in csv.DictReader(f)]
    linhas = []
    for ano, url in paginas:
        achados = escolher(baixar_texto(url), ano)
        print(f"{ano}: {len(achados)} meses")
        linhas += achados
    with open(SAIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ano", "mes", "arquivo", "url"])
        w.writerows(sorted(linhas))
    print(f"total: {len(linhas)} arquivos em {SAIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
