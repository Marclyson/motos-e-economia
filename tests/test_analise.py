"""Testes de mee.analise com dados sintéticos (sem o banco real)."""

from __future__ import annotations

import numpy as np

from mee.analise import amostra_h1, h1_painel, h1_principal, h1_sem_quebras, h2_corte, h2_principal

RNG = np.random.default_rng(2026)


def _linha_pais(iso3, nome, ano, motos, pib, pop, fonte="ITF", status="",
                carros=None, dest=True, urbano=None, dens=None):
    return (iso3, nome, dest, "grupo", ano, motos, status, carros, "", pib,
            pop, urbano, dens, False, fonte)


def test_h1_principal_sintetico_b_entre_menos_055_e_menos_045():
    rng = np.random.default_rng(7)
    lpib = rng.uniform(9, 11, 60)
    lmotos = 6 - 0.5 * lpib + rng.normal(0, 0.05, 60)
    linhas = [_linha_pais(f"P{i:02d}", f"Pais {i}", 2015, float(np.exp(m)),
                          float(np.exp(l)), 10_000_000)
              for i, (m, l) in enumerate(zip(lmotos, lpib))]
    amostra = amostra_h1(linhas)
    res = h1_principal(amostra)
    assert res["n"] == 60
    assert -0.55 < res["b"] < -0.45
    assert res["b"] < 0 and res["p"] < 0.05  # confirma = true


def test_sem_relacao_tem_p_maior_que_0_05():
    rng = np.random.default_rng(11)
    lpib = rng.uniform(9, 11, 200)
    lmotos = rng.normal(5, 1.0, 200)  # independente do pib
    linhas = [_linha_pais(f"P{i:02d}", f"Pais {i}", 2015, float(np.exp(m)),
                          float(np.exp(l)), 10_000_000)
              for i, (m, l) in enumerate(zip(lmotos, lpib))]
    amostra = amostra_h1(linhas)
    assert h1_principal(amostra)["p"] > 0.05


def test_amostra_h1_exclui_pop_baixa_e_usa_senatran_no_brasil():
    linhas = [
        _linha_pais("POP", "Pequeno", 2015, 10.0, 20_000.0, 600_000),
        _linha_pais("BRA", "Brasil", 2015, 999.0, 20_000.0, 200_000_000,
                    fonte="ITF", carros=300.0),
        _linha_pais("BRA", "Brasil", 2015, 100.0, 20_000.0, 200_000_000,
                    fonte="Senatran", carros=200.0),
        _linha_pais("FRA", "Franca", 2015, 50.0, 40_000.0, 65_000_000),
    ]
    amostra = amostra_h1(linhas)
    iso = {a["iso3"] for a in amostra}
    assert "POP" not in iso
    br = next(a for a in amostra if a["iso3"] == "BRA")
    assert br["motos_media"] == 100.0
    assert br["fonte_frota"] == "Senatran"
    assert br["n_anos"] == 1
    assert br["carros_media"] == 200.0


def test_pais_com_status_b_em_2017_sai_da_robustez2_mesmo_na_principal():
    linhas = []
    for k, iso in enumerate(["A", "B", "C"]):
        pib = 30_000.0 + 1_000.0 * k
        for ano in range(2015, 2020):
            status = "B" if iso == "B" and ano == 2017 else ""
            linhas.append(_linha_pais(iso, iso, ano, 50.0, pib,
                                      10_000_000, status=status))
    amostra = amostra_h1(linhas)
    assert [a["quebra"] for a in amostra if a["iso3"] == "B"] == [True]
    principal = h1_principal(amostra)
    robustez2 = h1_sem_quebras(amostra)
    assert principal["n"] == 3
    assert robustez2["n"] == 2


def test_painel_sintetico_b_entre_menos_035_e_menos_025():
    rng = np.random.default_rng(3)
    linhas = []
    for i in range(10):
        iso = f"C{i}"
        alpha = rng.normal(0, 0.5)
        for t, ano in enumerate(range(2010, 2025)):
            lpib = 10 + 0.3 * i + rng.normal(0, 0.3)
            gamma = 0.05 * t
            lmotos = alpha + gamma - 0.3 * lpib + rng.normal(0, 0.05)
            linhas.append(_linha_pais(iso, iso, ano, float(np.exp(lmotos)),
                                      float(np.exp(lpib)), 10_000_000))
    res = h1_painel(linhas, {f"C{i}" for i in range(10)})
    assert -0.35 < res["b"] < -0.25
    assert res["n_paises"] == 10


def test_h2_principal_rho_negativo_e_ic_reprodutivel():
    rng = np.random.default_rng(5)
    lpib = rng.uniform(8, 12, 120)
    part = np.clip(0.7 - 0.12 * (lpib - lpib.mean()) + rng.normal(0, 0.05, 120),
                   0, 1)
    pib = np.exp(lpib)
    r1 = h2_principal(part, pib)
    r2 = h2_principal(part, pib)
    assert r1["rho"] < 0
    assert r1["ic_inf"] == r2["ic_inf"]
    assert r1["ic_sup"] == r2["ic_sup"]


def test_corte_1pct_com_300_municipios_sobram_294():
    rng = np.random.default_rng(6)
    pib = rng.uniform(1000, 100_000, 300)
    part = rng.uniform(0, 1, 300)
    res = h2_corte(part, pib)
    assert res["n"] == 294
