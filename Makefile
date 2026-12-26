.PHONY: help setup dev-start dev-stop db-init db-reset test lint clean

# The local Docker database, so these targets can never touch another one
LOCAL_DATABASE_URL = postgresql://ptaskman_user:ptaskman_dev_password@localhost:5433/ptaskman

help:
	@echo "PTaskMan - Available Commands"
	@echo "=============================="
	@echo "setup        - Initial project setup (install dependencies, start DB)"
	@echo "dev-start    - Start all services for local development"
	@echo "dev-stop     - Stop all development services"
	@echo "db-init      - Create the tables in a new local database"
	@echo "db-reset     - Reset database (WARNING: deletes all data)"
	@echo "test         - Run all tests"
	@echo "lint         - Run the Python linter"
	@echo "clean        - Clean build artifacts and caches"

setup:
	@echo "Setting up PTaskMan development environment..."
	@echo "1. Starting Docker containers..."
	docker-compose up -d --wait
	@echo "2. Installing Python dependencies..."
	cd backend && pip install -r requirements.txt
	cd functions/shared && pip install -r requirements.txt
	@echo "3. Installing Node.js dependencies..."
	cd auth-service && npm install
	@echo "4. Creating database tables..."
	$(MAKE) db-init
	@echo "✅ Setup complete! Run 'make dev-start' to start development."

dev-start:
	@echo "Starting development environment..."
	docker-compose up -d
	@echo "Run these commands in separate terminals:"
	@echo "  Terminal 1: cd backend && uvicorn main:app --reload"
	@echo "  Terminal 2: cd auth-service && npm run dev"
	@echo "  Terminal 3: cd functions/fastmail_to_notion && functions-framework --target=main --debug"

dev-stop:
	@echo "Stopping development services..."
	docker-compose down

db-init:
	@echo "Creating database tables..."
	docker exec -i ptaskman-postgres psql -v ON_ERROR_STOP=1 -1 -U ptaskman_user -d ptaskman < auth-service/schema.sql
	cd backend && DATABASE_URL=$(LOCAL_DATABASE_URL) python -c "from app.core.database import Base, engine; import app.models.job; Base.metadata.create_all(engine)"

db-reset:
	@echo "⚠️  WARNING: This will delete all data!"
	@read -p "Are you sure? (yes/no): " confirm && [ "$$confirm" = "yes" ]
	docker-compose down -v
	docker-compose up -d --wait
	$(MAKE) db-init
	@echo "✅ Database reset complete"

test:
	@echo "Running tests..."
	cd backend && pytest
	cd auth-service && npm test

lint:
	@echo "Running linters..."
	cd backend && ruff check .
	cd functions/shared && ruff check .

clean:
	@echo "Cleaning build artifacts..."
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name "node_modules" -exec rm -rf {} +
	find . -type d -name "dist" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
