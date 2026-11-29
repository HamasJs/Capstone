.PHONY: dev test lint build up down eval eval-e2e

dev:
	docker compose up --build

up:
	docker compose up --build -d

down:
	docker compose down

test:
	cd backend && pytest

lint:
	cd backend && ruff check .
	cd frontend && npm run lint

build:
	cd frontend && npm run build
eval:
	cd backend && .venv/bin/python -m evaluation.run

eval-e2e:
	cd backend && .venv/bin/python -m evaluation.e2e
