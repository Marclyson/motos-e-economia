"""Reproduz os testes de hipótese do pré-registro (H1 e H2).

As funções de teste são puras: recebem listas/arrays e devolvem dicts.
main() abre dados/mee.duckdb, lê as tabelas gold, roda os testes e grava
resultado_testes, amostra_h1 e curva_ajustada.

Não usa pandas nem a API de fórmulas do statsmodels: as regressões usam
sm.OLS com matrizes numpy e os efeitos fixos são colunas dummy feitas com
numpy.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import statsmodels.api as sm
from scipy.stats import spearmanr

RAIZ = Path(__file__).resolve().parents[1]
BANCO = RAIZ / "dados" / "mee.duckdb"

# Índices das colunas de gold_pais_ano na ordem de SELECT *.
_ISO3, _NOME, _DEST, _GRUPO, _ANO, _MOTOS, _SM, _CARROS, _SC, _PIB, _POP, \
    _URB, _DENS, _PARCIAL, _FONTE = range(15)

# Índices das colunas de gold_municipio_ano na ordem de SELECT *.
_COD_IBGE, _UF, _MUN, _ANO_M, _MES_REF, _PARCIALM, _MOTOSM, _CICLOM, _AUTOM, \
    _CARROSM, _TOTALM, _PARTM, _POPM, _FPOPM, _PIBM, _MOTOSKM, _CARROSKM = range(17)

ANOS_H1 = range(2015, 2020)
ANOS_PAINEL = range(1994, 2025)
POP_MIN = 1_000_000
SEED_BOOT = 2026
N_BOOT = 10_000
ALFA = 0.05


def _fonte_brasil(iso3: str) -> str:
    return "Senatran" if iso3 == "BRA" else "ITF"


def _media(valores) -> float | None:
    valores = [v for v in valores if v is not None]
    return sum(valores) / len(valores) if valores else None


def amostra_h1(linhas) -> list[dict]:
    """Amostra de países para a H1: médias de 2015 a 2019.

    linhas: linhas de gold_pais_ano (tuplas na ordem das colunas da tabela).
    """
    por_pais: dict[str, list[tuple]] = {}
    for linha in linhas:
        por_pais.setdefault(linha[_ISO3], []).append(linha)
    saida = []
    for iso3, rows in por_pais.items():
        fonte = _fonte_brasil(iso3)
        rows = [r for r in rows if r[_FONTE] == fonte]
        sel = []
        quebra = False
        pops = []
        for r in rows:
            if r[_ANO] in ANOS_H1:
                if r[_SM] == "B":
                    quebra = True
                pops.append(r[_POP])
                if r[_MOTOS] is not None and r[_PIB] is not None:
                    sel.append(r)
        if not sel:
            continue
        pop_media = _media(pops)
        if pop_media is None or pop_media < POP_MIN:
            continue
        carros = [r[_CARROS] for r in sel if r[_CARROS] is not None]
        saida.append({
            "iso3": iso3,
            "nome": rows[0][_NOME],
            "destacado": bool(rows[0][_DEST]),
            "fonte_frota": fonte,
            "n_anos": len(sel),
            "motos_media": _media([r[_MOTOS] for r in sel]),
            "carros_media": _media(carros) if carros else None,
            "pib_media": _media([r[_PIB] for r in sel]),
            "populacao_media": pop_media,
            "quebra": quebra,
        })
    return saida


def _ols(y, x, groups=None):
    """OLS com matrizes numpy; erro HC3 por padrão (cluster se groups dado)."""
    x = np.asarray(x, dtype=float)
    if x.ndim == 1:
        x = x[:, None]
    X = sm.add_constant(x, prepend=True)
    y = np.asarray(y, dtype=float)
    if groups is None:
        return sm.OLS(y, X).fit(cov_type="HC3")
    return sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": np.asarray(groups)})


def _coef(res, idx: int) -> dict:
    ci = res.conf_int()[idx]
    return {
        "b": float(res.params[idx]),
        "ic_inf": float(ci[0]),
        "ic_sup": float(ci[1]),
        "p": float(res.pvalues[idx]),
        "n": int(res.nobs),
    }


def h1_principal(amostra) -> dict:
    """ln(motos_media) = a + b·ln(pib_media), erro HC3."""
    y = np.log([a["motos_media"] for a in amostra])
    x = np.log([a["pib_media"] for a in amostra])
    res = _ols(y, x)
    out = _coef(res, 1)
    out["a"] = float(res.params[0])
    return out


def h1_spearman(amostra) -> dict:
    """Spearman entre motos_media e pib_media na mesma amostra."""
    m = np.array([a["motos_media"] for a in amostra], dtype=float)
    p = np.array([a["pib_media"] for a in amostra], dtype=float)
    r = spearmanr(m, p)
    return {"rho": float(r.statistic), "p": float(r.pvalue), "n": len(m)}


def h1_sem_quebras(amostra) -> dict:
    """h1_principal sem os países com quebra de série em 2015-2019."""
    return h1_principal([a for a in amostra if not a["quebra"]])


def h1_painel(linhas, validos: set) -> dict:
    """Painel 1994-2024: ln(motos) = b·ln(pib) + dummies país + dummies ano,
    erro agrupado por país. linhas já devem ter fonte_frota correta."""
    y, x, g, an = [], [], [], []
    pais_idx: dict[str, int] = {}
    ano_idx: dict[int, int] = {}
    for r in linhas:
        if r[_ANO] not in ANOS_PAINEL:
            continue
        if r[_MOTOS] is None or r[_PIB] is None:
            continue
        if r[_ISO3] not in validos:
            continue
        if r[_FONTE] != _fonte_brasil(r[_ISO3]):
            continue
        y.append(np.log(r[_MOTOS]))
        x.append(np.log(r[_PIB]))
        if r[_ISO3] not in pais_idx:
            pais_idx[r[_ISO3]] = len(pais_idx)
        if r[_ANO] not in ano_idx:
            ano_idx[r[_ANO]] = len(ano_idx)
        g.append(pais_idx[r[_ISO3]])
        an.append(ano_idx[r[_ANO]])
    y = np.asarray(y)
    x = np.asarray(x)
    g = np.asarray(g)
    an = np.asarray(an)
    dp = (g[:, None] == np.arange(len(pais_idx))[None, :]).astype(float)
    da = (an[:, None] == np.arange(len(ano_idx))[None, :]).astype(float)
    X = np.column_stack([x, dp[:, 1:], da[:, 1:]])
    res = _ols(y, X, groups=g)
    out = _coef(res, 1)
    out["n_paises"] = len(pais_idx)
    return out


def h1_quadratico(amostra) -> dict:
    """Termo quadrático de ln(pib) na regressão principal."""
    lp = np.log([a["pib_media"] for a in amostra])
    y = np.log([a["motos_media"] for a in amostra])
    res = _ols(y, np.column_stack([lp, lp ** 2]))
    return _coef(res, 2)


def h1_razao(amostra) -> dict:
    """ln(motos_media / carros_media) contra ln(pib_media)."""
    sub = [a for a in amostra if a["carros_media"]]
    y = np.log([a["motos_media"] / a["carros_media"] for a in sub])
    x = np.log([a["pib_media"] for a in sub])
    res = _ols(y, x)
    return _coef(res, 1)


def h1_controles(amostra, linhas) -> dict:
    """Principal com urbanização média e ln(densidade média) como controles."""
    por_pais: dict[str, list[tuple]] = {}
    for linha in linhas:
        por_pais.setdefault(linha[_ISO3], []).append(linha)
    ys, xs, us, ds = [], [], [], []
    for a in amostra:
        rows = [r for r in por_pais[a["iso3"]]
                if r[_FONTE] == a["fonte_frota"] and r[_ANO] in ANOS_H1]
        urb = _media([r[_URB] for r in rows if r[_URB] is not None])
        dens = _media([r[_DENS] for r in rows if r[_DENS] is not None])
        if urb is None or dens is None or dens <= 0:
            continue
        ys.append(np.log(a["motos_media"]))
        xs.append(np.log(a["pib_media"]))
        us.append(urb)
        ds.append(np.log(dens))
    res = _ols(ys, np.column_stack([xs, us, ds]))
    return _coef(res, 1)


def _boots_spearman(part, pib) -> np.ndarray:
    rng = np.random.default_rng(SEED_BOOT)
    n = len(part)
    out = np.empty(N_BOOT)
    for i in range(N_BOOT):
        idx = rng.integers(0, n, n)
        out[i] = spearmanr(part[idx], pib[idx]).statistic
    return out


def h2_principal(part, pib) -> dict:
    """Spearman participação vs PIB per capita com IC por bootstrap (10.000)."""
    part = np.asarray(part, dtype=float)
    pib = np.asarray(pib, dtype=float)
    r = spearmanr(part, pib)
    boots = _boots_spearman(part, pib)
    ic = np.percentile(boots, [2.5, 97.5])
    return {
        "rho": float(r.statistic),
        "p": float(r.pvalue),
        "ic_inf": float(ic[0]),
        "ic_sup": float(ic[1]),
        "n": len(part),
    }


def h2_uf(part, lpib, ufs) -> dict:
    """participação = a + b·ln(PIB per capita) + dummies de UF, erro HC3."""
    ufs = np.asarray(ufs)
    uniq = np.unique(ufs)
    d = (ufs[:, None] == uniq[None, :]).astype(float)
    res = _ols(np.asarray(part, dtype=float),
               np.column_stack([np.asarray(lpib, dtype=float), d[:, 1:]]))
    return _coef(res, 1)


def h2_spearman_motos(motos_por_mil, pib) -> dict:
    """Spearman motos_por_mil vs pib_per_capita com IC por bootstrap."""
    return h2_principal(np.asarray(motos_por_mil, dtype=float),
                        np.asarray(pib, dtype=float))


def h2_corte(part, pib) -> dict:
    """h2_principal sem o 1% menor e o 1% maior pib_per_capita (corte estrito)."""
    pib = np.asarray(pib, dtype=float)
    part = np.asarray(part, dtype=float)
    p1 = float(np.percentile(pib, 1))
    p99 = float(np.percentile(pib, 99))
    m = (pib > p1) & (pib < p99)
    return h2_principal(part[m], pib[m])


def _confirma(valor: float | None, p: float | None) -> bool | None:
    if valor is None or p is None:
        return None
    return bool(valor < 0 and p < ALFA)


def gravar(con, resultado, amostra, curva) -> None:
    """Cria (ou substitui) as três tabelas de saída no banco."""
    con.execute(
        "CREATE OR REPLACE TABLE resultado_testes ("
        "hipotese VARCHAR, teste VARCHAR, rotulo VARCHAR, estatistica VARCHAR,"
        " valor DOUBLE, ic_inf DOUBLE, ic_sup DOUBLE, p DOUBLE, n BIGINT,"
        " sinal_esperado VARCHAR, confirma BOOLEAN)"
    )
    con.executemany(
        "INSERT INTO resultado_testes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        resultado,
    )
    con.execute(
        "CREATE OR REPLACE TABLE amostra_h1 ("
        "iso3 VARCHAR, nome VARCHAR, destacado BOOLEAN, fonte_frota VARCHAR,"
        " n_anos BIGINT, motos_media DOUBLE, carros_media DOUBLE,"
        " pib_media DOUBLE, populacao_media DOUBLE, quebra BOOLEAN)"
    )
    con.executemany(
        "INSERT INTO amostra_h1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(a["iso3"], a["nome"], a["destacado"], a["fonte_frota"], a["n_anos"],
          a["motos_media"], a["carros_media"], a["pib_media"],
          a["populacao_media"], a["quebra"]) for a in amostra],
    )
    con.execute(
        "CREATE OR REPLACE TABLE curva_ajustada (pib_ppc DOUBLE, motos_prevista DOUBLE)"
    )
    con.executemany("INSERT INTO curva_ajustada VALUES (?, ?)", curva)


def curva_ajustada(amostra, principal) -> list[tuple]:
    """50 pontos de pib_ppc igualmente espaçados em ln com motos_prevista."""
    pibs = [a["pib_media"] for a in amostra]
    lo = min(np.log(p) for p in pibs)
    hi = max(np.log(p) for p in pibs)
    pontos = np.exp(np.linspace(lo, hi, 50))
    a = principal["a"]
    b = principal["b"]
    return [(float(p), float(np.exp(a + b * np.log(p)))) for p in pontos]


def _linha_resultado(hipotese, teste, rotulo, estatistica, res) -> tuple:
    confirma = _confirma(res["b"], res["p"]) if estatistica == "b" else None
    return (hipotese, teste, rotulo, estatistica, res["b"], res["ic_inf"],
            res["ic_sup"], res["p"], res["n"], "negativo", confirma)


def main() -> int:
    with duckdb.connect(str(BANCO)) as con:
        pais = con.execute(
            "SELECT * FROM gold_pais_ano ORDER BY iso3, ano, fonte_frota"
        ).fetchall()
        mun = con.execute(
            "SELECT * FROM gold_municipio_ano WHERE ano = 2022"
        ).fetchall()

    amostra = amostra_h1(pais)
    validos = {a["iso3"] for a in amostra}

    # H1
    pr = h1_principal(amostra)
    sp = h1_spearman(amostra)
    rq = h1_sem_quebras(amostra)
    panel = h1_painel(pais, validos)
    qd = h1_quadratico(amostra)
    ra = h1_razao(amostra)
    co = h1_controles(amostra, pais)

    # H2
    mun_h2 = [r for r in mun
              if r[_COD_IBGE] is not None and r[_PARTM] is not None
              and r[_PIBM] is not None]
    part = [r[_PARTM] for r in mun_h2]
    pibm = [r[_PIBM] for r in mun_h2]
    ufs = [r[_UF] for r in mun_h2]
    motoskm = [r[_MOTOSKM] for r in mun_h2]
    lpibm = [np.log(p) for p in pibm]

    h2p = h2_principal(part, pibm)
    h2r1 = h2_uf(part, lpibm, ufs)
    h2r2 = h2_spearman_motos(motoskm, pibm)
    h2r3 = h2_corte(part, pibm)

    resultado = [
        ("H1", "Motos vs PIB per capita (países, média 2015-2019)", "principal",
         "b", pr["b"], pr["ic_inf"], pr["ic_sup"], pr["p"], pr["n"],
         "negativo", _confirma(pr["b"], pr["p"])),
        ("H1", "Spearman entre motos_media e pib_media (mesma amostra)", "robustez",
         "rho", sp["rho"], None, None, sp["p"], sp["n"], "negativo",
         _confirma(sp["rho"], sp["p"])),
        ("H1", "Sem países com quebra de série (status_motos = B em 2015-2019)",
         "robustez", "b", rq["b"], rq["ic_inf"], rq["ic_sup"], rq["p"], rq["n"],
         "negativo", _confirma(rq["b"], rq["p"])),
        ("H1", "Painel 1994-2024, efeitos país e ano, erro agrupado por país",
         "robustez", "b", panel["b"], panel["ic_inf"], panel["ic_sup"],
         panel["p"], panel["n"], "negativo", _confirma(panel["b"], panel["p"])),
        ("H1", "Termo quadrático de ln(PIB per capita)", "exploratório", "b",
         qd["b"], qd["ic_inf"], qd["ic_sup"], qd["p"], qd["n"], None, None),
        ("H1", "ln(motos_media / carros_media) contra ln(pib_media)",
         "exploratório", "b", ra["b"], ra["ic_inf"], ra["ic_sup"], ra["p"],
         ra["n"], None, None),
        ("H1", "Principal com urbanização e ln(densidade) como controles",
         "exploratório", "b", co["b"], co["ic_inf"], co["ic_sup"], co["p"],
         co["n"], None, None),
        ("H2", "Spearman participação motos vs PIB per capita (municípios 2022)",
         "principal", "rho", h2p["rho"], h2p["ic_inf"], h2p["ic_sup"],
         h2p["p"], h2p["n"], "negativo", _confirma(h2p["rho"], h2p["p"])),
        ("H2", "Participação vs ln(PIB per capita) com dummies de UF",
         "robustez", "b", h2r1["b"], h2r1["ic_inf"], h2r1["ic_sup"],
         h2r1["p"], h2r1["n"], "negativo", _confirma(h2r1["b"], h2r1["p"])),
        ("H2", "Spearman motos_por_mil vs PIB per capita (bootstrap igual)",
         "robustez", "rho", h2r2["rho"], h2r2["ic_inf"], h2r2["ic_sup"],
         h2r2["p"], h2r2["n"], "negativo", _confirma(h2r2["rho"], h2r2["p"])),
        ("H2", "Sem o 1% menor e o 1% maior PIB per capita municipal",
         "robustez", "rho", h2r3["rho"], h2r3["ic_inf"], h2r3["ic_sup"],
         h2r3["p"], h2r3["n"], "negativo", _confirma(h2r3["rho"], h2r3["p"])),
    ]

    curva = curva_ajustada(amostra, pr)

    with duckdb.connect(str(BANCO)) as con:
        gravar(con, resultado, amostra, curva)
        rows = con.execute(
            "SELECT hipotese, teste, rotulo, estatistica, valor, ic_inf, "
            "ic_sup, p, n, sinal_esperado, confirma FROM resultado_testes"
            " ORDER BY hipotese, rotulo"
        ).fetchall()

    cols = ["hipotese", "teste", "rotulo", "estatistica", "valor", "ic_inf",
            "ic_sup", "p", "n", "sinal_esperado", "confirma"]
    print(" | ".join(cols))
    for row in rows:
        print(" | ".join("" if v is None else f"{v:.6g}" if isinstance(v, float)
                         else str(v) for v in row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
