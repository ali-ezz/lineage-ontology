PYTHON ?= python3
VENV   := .venv
BIN    := $(VENV)/bin
STAMP  := $(VENV)/.installed

.PHONY: all help venv build kinship validate docs clean

all: validate

help:
	@echo "make build     regenerate ontology/lineage.owl + lineage.ttl from scripts/build_ontology.py"
	@echo "make kinship   regenerate ontology/lineage-kinship.owl + .ttl from scripts/build_kinship.py"
	@echo "make validate  run HermiT, DL queries, SPARQL and the rubric checks (writes results/)"
	@echo "make docs      build the HTML documentation site into site/ (deployed to GitHub Pages by CI)"
	@echo "make clean     remove the virtual environment and caches"

$(STAMP): requirements.txt
	$(PYTHON) -m venv $(VENV)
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

docs: $(STAMP)
	$(BIN)/python scripts/build_docs.py

clean:
	rm -rf $(VENV) site scripts/__pycache__

.PHONY: report
report: report/.venv/.installed
	report/.venv/bin/python report/build.py

report/.venv/.installed: report/requirements.txt
	$(PYTHON) -m venv report/.venv
	report/.venv/bin/python -m pip install --quiet -r report/requirements.txt
	@touch $@
