PYTHON ?= python3
MAX_PER_CATEGORY ?= 1000

.PHONY: test download prepare audit train predict search-index verify web all

test:
	cd backend && $(PYTHON) -m unittest discover -s tests -v

download:
	cd backend && $(PYTHON) scripts/download_vietnamese.py

prepare:
	cd backend && $(PYTHON) scripts/prepare_vietnamese.py data/raw/vietnamese-medical-dataset.jsonl --output-dir data/processed --max-per-category $(MAX_PER_CATEGORY)

audit:
	cd backend && $(PYTHON) scripts/audit_dataset.py

train:
	cd backend && $(PYTHON) -m ml.train_nb

predict:
	cd backend && $(PYTHON) -m ml.predict_nb "$(QUERY)"

search-index:
	cd backend && $(PYTHON) -m ml.build_search

verify:
	cd backend && $(PYTHON) scripts/verify_project.py

web:
	cd backend && $(PYTHON) -m server

all:
	$(PYTHON) run_pipeline.py

