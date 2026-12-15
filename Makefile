# Weekly business review pipeline. Run `make all` to rebuild everything from the raw data.
PY ?= python3
export PYTHONPATH := src

.PHONY: all install data db quality metrics charts excel memo docs test vba-check clean

all: data db quality metrics charts excel memo docs

install:
	$(PY) -m pip install -r requirements.txt

data:
	$(PY) -m wbr.download

db:
	$(PY) -m wbr.load

quality:
	$(PY) -m wbr.quality

metrics:
	$(PY) -m wbr.metrics $(if $(WEEK),--week $(WEEK),)

charts:
	$(PY) -m wbr.charts

excel:
	$(PY) -m wbr.excel_report

memo:
	$(PY) -m wbr.memo

docs:
	$(PY) -m wbr.definitions

test:
	$(PY) -m pytest -q

# Needs LibreOffice and python3-uno; runs the VBA module headless.
vba-check:
	python3 tools/check_vba.py

clean:
	rm -f data/wbr.db
