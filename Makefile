PYTHON ?= python3
VENV   := .venv
BIN    := $(VENV)/bin
STAMP  := $(VENV)/.installed

.PHONY: all help venv build validate clean

all: validate

help:
	@echo "make build     regenerate ontology/lineage.owl + lineage.ttl from scripts/build_ontology.py"
	@echo "make validate  run HermiT, DL queries, SPARQL and the rubric checks (writes results/)"
	@echo "make clean     remove the virtual environment and caches"

$(STAMP): requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(BIN)/python -m pip install --quiet --upgrade pip
	$(BIN)/python -m pip install --quiet -r requirements.txt
	@touch $(STAMP)

venv: $(STAMP)

build: $(STAMP)
	$(BIN)/python scripts/build_ontology.py

validate: $(STAMP)
	$(BIN)/python scripts/validate.py

clean:
	rm -rf $(VENV) scripts/__pycache__
