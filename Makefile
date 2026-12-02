.PHONY: install dev backend frontend test lint format

install:
	cd backend && uv sync
	cd frontend && npm install

# Runs the API and the web app together; open the URL Vite prints.
dev:
	$(MAKE) -j2 backend frontend

backend:
	cd backend && uv run uvicorn vocab.app:app_from_env --factory --reload --port 8000 --env-file ../.env

frontend:
	cd frontend && npm run dev

test:
	cd backend && uv run pytest
	cd frontend && npm test

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd frontend && npm run lint && npx tsc -b

format:
	cd backend && uv run ruff check --fix . && uv run ruff format .
