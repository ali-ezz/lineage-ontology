PYTHON ?= python3
VENV   := .venv
BIN    := $(VENV)/bin
STAMP  := $(VENV)/.installed

.PHONY: all help venv build kinship validate docs clean app test-app test

all: validate

help:
	@echo "make build     regenerate ontology/lineage.owl + lineage.ttl from scripts/build_ontology.py"
	@echo "make kinship   regenerate ontology/lineage-kinship.owl + .ttl from scripts/build_kinship.py"
	@echo "make validate  run HermiT, DL queries, SPARQL and the rubric checks (writes results/)"
	@echo "make app       start Lineage Explorer, the local web app, on http://127.0.0.1:8404/"
	@echo "make test-app  run the Lineage Explorer API tests (pytest, app/tests)"
	@echo "make test      make validate + make test-app"
	@echo "make docs      build the HTML documentation site into site/ (deployed to GitHub Pages by CI)"
	@echo "make clean     remove the virtual environment and caches"

# `python -m venv` refuses to run over a symlinked .venv, so create it only when
# there is no working interpreter in it; otherwise just update the packages.
$(STAMP): requirements.txt
	$(BIN)/python -c "" 2>/dev/null || $(PYTHON) -m venv $(VENV)
	$(BIN)/python -m pip install --quiet --upgrade pip
	$(BIN)/python -m pip install --quiet -r requirements.txt
	@touch $(STAMP)

venv: $(STAMP)

build: $(STAMP)
	$(BIN)/python scripts/build_ontology.py

kinship: $(STAMP)
	$(BIN)/python scripts/build_kinship.py

validate: $(STAMP)
	$(BIN)/python scripts/validate.py

app: $(STAMP)
	$(BIN)/python app/server.py

test-app: $(STAMP)
	$(BIN)/python -m pytest app/tests -q -p no:cacheprovider

test: validate test-app

docs: $(STAMP)
	$(BIN)/python scripts/build_docs.py

clean:
	rm -rf $(VENV) site scripts/__pycache__ app/__pycache__ app/lineage_app/__pycache__ app/tests/__pycache__

.PHONY: report
report: report/.venv/.installed
	report/.venv/bin/python report/build.py

report/.venv/.installed: report/requirements.txt
	report/.venv/bin/python -c "" 2>/dev/null || $(PYTHON) -m venv report/.venv
	report/.venv/bin/python -m pip install --quiet -r report/requirements.txt
	@touch $@
