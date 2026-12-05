.PHONY: install test lint eval ui api docker
install:
	pip install -e ".[dev]"
test:
	RECLAMIA_OFFLINE=1 pytest -q
lint:
	ruff check src tests eval
eval:
	python eval/run_eval.py
ui:
	python -m reclamia.ui
api:
	uvicorn reclamia.api:app --reload
docker:
	docker build -t reclamia . && docker run --rm -p 7860:7860 --env-file .env reclamia
