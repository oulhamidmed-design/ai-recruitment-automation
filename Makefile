VENV ?= .venv

install:
	python3 -m venv $(VENV) && $(VENV)/bin/pip install -r requirements-dev.txt

test:               ## 22 tests (fake LLM, SQLite)
	$(VENV)/bin/python -m pytest

lint:
	$(VENV)/bin/ruff check . && $(VENV)/bin/ruff format --check .

up:                 ## n8n + API + Ollama + PostgreSQL + Mailpit
	test -f .env || cp .env.example .env
	docker compose up -d --build

demo:               ## send the three sample CVs through the n8n workflow (about 1-3 min per CV on CPU)
	@echo "Waiting for n8n to register the webhook..."
	@# a GET does not run the workflow; n8n answers "Did you mean ... POST" once the webhook is live
	@until curl -s http://localhost:5678/webhook/candidature | grep -q "POST request"; do sleep 3; done
	for f in samples/cvs/*; do curl -s -m 600 -F cv=@$$f -F job_id=1 http://localhost:5678/webhook/candidature; echo; done

.PHONY: install test lint up demo
