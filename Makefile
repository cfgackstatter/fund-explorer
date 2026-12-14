PYTHON ?= ./venv/bin/python
VENV   ?= venv

.PHONY: help venv ensure-venv install run notebook clean

help:
	@echo "Targets:"
	@echo "  make venv       Create ./venv with the current python3"
	@echo "  make install    Install the package (rebuilds venv after a Python upgrade)"
	@echo "  make run        Start the Dash app"
	@echo "  make notebook   Print how to open Funds.ipynb"
	@echo "  make clean      Remove the virtualenv and caches"

venv:
	rm -rf $(VENV)
	python3 -m venv $(VENV)
	$(PYTHON) -m pip install -U pip
	@echo "Created $(VENV). Run: make install"

# Recreate the venv when it is missing or built for a different Python.
ensure-venv:
	@sys=$$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])'); \
	ven=$$($(PYTHON) -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo none); \
	if [ "$$sys" != "$$ven" ]; then \
	  echo "Rebuilding venv for Python $$sys (found $$ven)"; \
	  rm -rf $(VENV); \
	  python3 -m venv $(VENV); \
	  $(PYTHON) -m pip install -U pip; \
	fi

install: ensure-venv $(VENV)/.installed

$(VENV)/.installed: pyproject.toml | ensure-venv
	$(PYTHON) -m pip install -U pip
	$(PYTHON) -m pip install -e .
	@touch $@

run: install
	@echo "Tip: export EDGAR_IDENTITY='Your Name you@example.com'"
	$(PYTHON) -m fund_explorer

notebook:
	@echo "Activate the venv, then open Funds.ipynb in Jupyter/VS Code:"
	@echo "  source venv/bin/activate"
	@echo "  jupyter notebook Funds.ipynb   # if jupyter is installed"

clean:
	rm -rf $(VENV) *.egg-info fund_explorer.egg-info
	find . -type d -name '__pycache__' -not -path './venv/*' -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '*.pyc' -not -path './venv/*' -delete 2>/dev/null || true
