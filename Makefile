.PHONY: help setup dev-start dev-stop clean test deploy

help:
	@echo "PTaskMan - Available Commands"
	@echo "=============================="
	@echo "setup        - Initial project setup (install dependencies, start DB)"
	@echo "dev-start    - Start all services for local development"
	@echo "dev-stop     - Stop all development services"
	@echo "db-migrate   - Run database migrations"
	@echo "db-reset     - Reset database (WARNING: deletes all data)"
	@echo "test         - Run all tests"
	@echo "lint         - Run linters (Python + Node)"
	@echo "clean        - Clean build artifacts and caches"
	@echo "deploy       - Deploy all services to Google Cloud"

setup:
	@echo "Setting up PTaskMan development environment..."
	@echo "1. Starting Docker containers..."
	docker-compose up -d
	@echo "2. Installing Python dependencies..."
	cd backend && pip install -r requirements.txt
	cd functions/shared && pip install -r requirements.txt
	@echo "3. Installing Node.js dependencies..."
	cd auth-service && npm install
	cd frontend && npm install
	@echo "4. Running database migrations..."
	cd database && alembic upgrade head
	@echo "✅ Setup complete! Run 'make dev-start' to start development."

dev-start:
	@echo "Starting development environment..."
	docker-compose up -d
	@echo "Run these commands in separate terminals:"
	@echo "  Terminal 1: cd backend && uvicorn main:app --reload"
	@echo "  Terminal 2: cd auth-service && npm run dev"
	@echo "  Terminal 3: cd frontend && npm run dev"
	@echo "  Terminal 4: cd functions/fastmail_to_notion && functions-framework --target=main --debug"

dev-stop:
	@echo "Stopping development services..."
	docker-compose down

db-migrate:
	@echo "Running database migrations..."
	cd database && alembic upgrade head

db-reset:
	@echo "⚠️  WARNING: This will delete all data!"
	@read -p "Are you sure? (yes/no): " confirm && [ "$$confirm" = "yes" ]
	docker-compose down -v
	docker-compose up -d
	cd database && alembic upgrade head
	@echo "✅ Database reset complete"

test:
	@echo "Running tests..."
	cd backend && pytest
	cd auth-service && npm test
	cd frontend && npm test

lint:
	@echo "Running linters..."
	cd backend && ruff check .
	cd functions/shared && ruff check .
	cd auth-service && npm run lint
	cd frontend && npm run lint

clean:
	@echo "Cleaning build artifacts..."
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name "node_modules" -exec rm -rf {} +
	find . -type d -name "dist" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

deploy:
	@echo "Deploying to Google Cloud..."
	@echo "This will deploy all services to production."
	@read -p "Continue? (yes/no): " confirm && [ "$$confirm" = "yes" ]
	./scripts/deploy.sh
