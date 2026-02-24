.PHONY: help install install-dev test lint format clean run docker-up docker-down

help:
	@echo "Available commands:"
	@echo "  make install       - Install backend dependencies"
	@echo "  make install-dev   - Install backend dev dependencies"
	@echo "  make test          - Run backend tests"
	@echo "  make lint          - Run ruff linter"
	@echo "  make format        - Format code with ruff"
	@echo "  make clean         - Remove cache and build files"
	@echo "  make run           - Run backend locally"
	@echo "  make docker-up     - Start all services with Docker"
	@echo "  make docker-down   - Stop all services"

install:
	cd backend && pip install -r requirements.txt

install-dev:
	cd backend && pip install -r requirements-dev.txt

test:
	cd backend && pytest

lint:
	cd backend && ruff check .

format:
	cd backend && ruff format .

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type d -name .coverage -exec rm -rf {} +
	find . -type d -name htmlcov -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

run:
	cd backend && uvicorn reconciliation.api.app:app --reload

docker-up:
	docker compose up --build

docker-down:
	docker compose down