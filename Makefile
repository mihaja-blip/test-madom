.PHONY: help install dev build up down logs shell migrate seed test lint format clean

# Default target
help:
	@echo "MaDoM - Malagasy Domain Manager"
	@echo ""
	@echo "Available commands:"
	@echo "  make install     - Install dependencies"
	@echo "  make dev         - Start development environment"
	@echo "  make build       - Build Docker images"
	@echo "  make up          - Start all services"
	@echo "  make down        - Stop all services"
	@echo "  make logs        - View logs"
	@echo "  make shell       - Open backend shell"
	@echo "  make migrate     - Run database migrations"
	@echo "  make seed        - Seed database with sample data"
	@echo "  make test        - Run tests"
	@echo "  make lint        - Run linters"
	@echo "  make format      - Format code"
	@echo "  make clean       - Clean up"

# Install dependencies
install:
	cd backend && pip install -r requirements.txt
	cd frontend && npm install

# Start development environment
dev:
	docker-compose up postgres redis -d
	@echo "Starting backend..."
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
	@echo "Starting frontend..."
	cd frontend && npm run dev

# Build Docker images
build:
	docker-compose build

# Start all services
up:
	docker-compose up -d

# Start with production profile
up-prod:
	docker-compose --profile production up -d

# Stop all services
down:
	docker-compose down

# View logs
logs:
	docker-compose logs -f

# View specific service logs
logs-backend:
	docker-compose logs -f backend

logs-frontend:
	docker-compose logs -f frontend

logs-celery:
	docker-compose logs -f celery-worker celery-beat

# Open backend shell
shell:
	docker-compose exec backend /bin/bash

# Open database shell
db-shell:
	docker-compose exec postgres psql -U madom -d madom

# Run database migrations
migrate:
	docker-compose exec backend alembic upgrade head

# Create new migration
migration:
	docker-compose exec backend alembic revision --autogenerate -m "$(name)"

# Seed database
seed:
	docker-compose exec backend python -m scripts.seed_data

# Run tests
test:
	docker-compose exec backend pytest -v

test-cov:
	docker-compose exec backend pytest -v --cov=app --cov-report=html

# Run linters
lint:
	cd backend && ruff check .
	cd backend && mypy app
	cd frontend && npm run lint

# Format code
format:
	cd backend && black .
	cd backend && ruff check --fix .
	cd frontend && npm run format

# Clean up
clean:
	docker-compose down -v
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type d -name .mypy_cache -exec rm -rf {} +
	find . -type d -name node_modules -exec rm -rf {} +
	find . -type d -name dist -exec rm -rf {} +

# Generate OpenAPI schema
openapi:
	curl http://localhost:8000/api/v1/openapi.json > docs/openapi.json

# Create superuser
create-superuser:
	docker-compose exec backend python -m scripts.create_superuser
