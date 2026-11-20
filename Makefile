SHELL := /bin/bash

ifneq ($(wildcard .env),)
  include .env
endif

DB ?= $(if $(DB_NAME),$(DB_NAME),obs)
DB_HOST ?= localhost
DB_PORT ?= 5431
PSQL = psql -v ON_ERROR_STOP=1 -h $(DB_HOST) -p $(DB_PORT) -d $(DB)

ifneq ($(wildcard .venv/bin/python),)
  VENV_PY ?= .venv/bin/python
else ifneq ($(wildcard $(HOME)/.obs_venv/bin/python),)
  VENV_PY ?= $(HOME)/.obs_venv/bin/python
else
  VENV_PY ?= python3
endif

.PHONY: db-reset sql-test py-test test gui train-risk demo-explain demo-deadlock backup

db-reset:
	$(PSQL) -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
	$(PSQL) -f sql/001_sema.sql
	$(PSQL) -f sql/002_kurallar.sql
	$(PSQL) -f sql/003_ornek_veri.sql
	$(PSQL) -f sql/004_mezuniyet.sql
	$(PSQL) -f sql/005_indeksler.sql
	$(PSQL) -f sql/006_api.sql
	$(PSQL) -f sql/007_yetki.sql
	$(PSQL) -f sql/008_kurumsal_veri_ve_giris.sql
	$(PSQL) -f sql/009_yonetici_ekleme_ve_optimizasyon.sql

sql-test:
	@set -euo pipefail; \
	cikti=$$(mktemp); \
	trap 'rm -f "$$cikti"' EXIT; \
	for f in tests/001_testler.sql tests/002_mezuniyet_testleri.sql tests/004_api_testleri.sql tests/005_yetki_testleri.sql; do \
		echo "=== $$f ==="; \
		$(PSQL) -f "$$f" 2>&1 | tee -a "$$cikti"; \
	done; \
	gecen=$$(grep -c 'PASS |' "$$cikti" || true); \
	kalan=$$(grep -c 'FAIL |' "$$cikti" || true); \
	echo "=== SQL Test Özeti: $$gecen PASS, $$kalan FAIL ==="; \
	test "$$gecen" -gt 0 && test "$$kalan" -eq 0

py-test:
	$(VENV_PY) tests/006_eszamanlilik_testi.py
	$(VENV_PY) -m unittest tests/007_ai_sql_guvenlik_testi.py

test: sql-test py-test

gui:
	$(VENV_PY) -m app.main

train-risk:
	$(VENV_PY) betikler/risk_modeli_egit.py

demo-explain:
	$(VENV_PY) betikler/veri_uret_ve_explain.py

demo-deadlock:
	$(VENV_PY) betikler/izolasyon_ve_deadlock_demo.py

backup:
	bash betikler/yedekle_ve_geri_yukle.sh
