PYTHON ?= python
APP ?= app.main:app

.PHONY: install run test lint format typecheck check migrate revision seed up down logs web-install web-dev web-build

install:
	$(PYTHON) -m pip install -e ".[dev,postgres]"

run:
	$(PYTHON) -m uvicorn $(APP) --reload --host 127.0.0.1 --port 8000

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .

format:
	$(PYTHON) -m ruff check --fix .
	$(PYTHON) -m ruff format .

typecheck:
	$(PYTHON) -m mypy app

check: lint typecheck test

migrate:
	$(PYTHON) -m alembic upgrade head

revision:
	@test -n "$(m)" || (echo "用法: make revision m='add xxx'" && exit 1)
	$(PYTHON) -m alembic revision --autogenerate -m "$(m)"

seed:
	$(PYTHON) -m scripts.seed

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f api

web-install:
	cd frontend && npm install

web-dev:
	cd frontend && npm run dev

web-build:
	cd frontend && npm run build
