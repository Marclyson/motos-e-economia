import importlib
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[1]

MODULOS = [
    "senatran_paginas",
    "senatran_ler",
    "ibge_ler",
    "bm_ler",
    "itf_ler",
    "transformar",
    "analise",
    "exportar",
]


def test_importa_os_oito_modulos_de_mee():
    for nome in MODULOS:
        importlib.import_module(f"mee.{nome}")


def test_pre_registro_tem_a_linha_da_h1():
    texto = (RAIZ / "pre-registro.md").read_text(encoding="utf-8")
    assert "## H1: motos e renda entre países (principal)" in texto


def test_gitignore_tem_ambiente_e_dados():
    linhas = (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in linhas
    assert ".venv/" in linhas
    assert "dados/bronze/" in linhas
