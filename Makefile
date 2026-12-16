.PHONY: help install lint format test sample demo clean

help:  ## list the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/ -/'

install:  ## editable install with development tools
	pip install -e ".[dev]"

lint:  ## static checks (no changes)
	ruff check . && ruff format --check .

format:  ## apply formatting and safe fixes
	ruff check --fix . && ruff format .

test:  ## offline test suite (network tests are deselected)
	pytest

sample:  ## synthetic data pair and hazard raster in data/sample
	eubucco-explorer sample --out-dir data/sample

demo: sample  ## profile, compare and tabulate exposure on the synthetic data
	eubucco-explorer profile data/sample/eubucco_like.parquet --out reports/demo
	eubucco-explorer compare data/sample/eubucco_like.parquet data/sample/variant_like.parquet
	eubucco-explorer exposure data/sample/eubucco_like.parquet data/sample/pga.tif --out reports/demo/exposure.csv

clean:  ## remove generated files
	rm -rf reports data/sample .pytest_cache .ruff_cache
