.PHONY: install carga gold analise painel test check incremental

install:
	pip install -r requirements.txt

carga:
	python -m mee.senatran_paginas && python -m mee.senatran_ler && python -m mee.municipios && python -m mee.ibge_ler && python -m mee.bm_ler && python -m mee.itf_ler

gold:
	python -m mee.transformar

analise:
	python -m mee.analise && python -m mee.exportar

painel:
	python scripts/pbip/gerar_pbip.py

test:
	python -m pytest -q

check:
	ruff check .

incremental:
	python scripts/conferir_incremental.py
