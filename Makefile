PYTHON ?= ./venv/bin/python
PIP    ?= ./venv/bin/pip
VENV   ?= venv

.PHONY: help venv install run notebook clean

help:
	@echo "Targets:"
	@echo "  make venv       Create virtualenv at ./venv"
	@echo "  make install    Install requirements into venv"
	@echo "  make run        Start the Dash app"
	@echo "  make notebook   Print how to open Funds.ipynb"
	@echo "  make clean      Remove caches"

venv:
	python3 -m venv $(VENV)
	$(PYTHON) -m pip install -U pip
	@echo "Created $(VENV). Run: make install"

install: $(VENV)/bin/python
	$(PYTHON) -m pip install -r requirements.txt

$(VENV)/bin/python:
	$(MAKE) venv

run: $(VENV)/bin/python
	@echo "Tip: export EDGAR_IDENTITY='Your Name you@example.com'"
	$(PYTHON) application.py

notebook:
	@echo "Activate the venv, then open Funds.ipynb in Jupyter/VS Code:"
	@echo "  source venv/bin/activate"
	@echo "  jupyter notebook Funds.ipynb   # if jupyter is installed"

clean:
	find . -type d -name '__pycache__' -not -path './venv/*' -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '*.pyc' -not -path './venv/*' -delete 2>/dev/null || true
