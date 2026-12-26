# Getting Started with PTaskMan

This guide will help you set up the PTaskMan development environment from scratch.

## Prerequisites

Before you begin, ensure you have the following installed:

- **Python 3.11+** - For Cloud Functions and FastAPI backend
  - Mac: Use `python3` (Homebrew installs as `python3`)
  - Windows/Linux: Use `python`
- **Node.js 20+** - For auth service and frontend
- **Docker & Docker Compose** - For local PostgreSQL
- **Google Cloud SDK** (`gcloud` CLI) - For GCP integration
- **Make** - For convenience commands (optional but recommended)

## Initial Setup

### 1. Clone and Navigate to Project

```bash
cd ptaskman
```

### 2. Set Up Environment Variables

Each service needs its own `.env.local` file:

```bash
# Root level (optional)
cp .env.example .env.local

# Cloud Functions
cp functions/fastmail_to_notion/.env.example functions/fastmail_to_notion/.env.local

# FastAPI Backend
cp backend/.env.example backend/.env.local

# Better Auth Service
cp auth-service/.env.example auth-service/.env.local

# Frontend (when created)
# cp frontend/.env.example frontend/.env.local
```

**Important**: Edit each `.env.local` file and fill in your actual credentials:
- Fastmail API token
- Notion API tokens and database IDs
- Sunsama API token and email
- SMTP credentials

### 3. Start Local Database

```bash
# Start PostgreSQL and pgAdmin
docker-compose up -d

# Check that containers are running
docker-compose ps
```

You can access:
- **PostgreSQL**: `localhost:5432`
- **pgAdmin**: `http://localhost:5050` (admin@ptaskman.local / admin)

### 4. Install Dependencies

#### Python (Backend + Functions)

```bash
# FastAPI Backend
cd backend
python3 -m venv venv  # Use python3 on Mac, python on Windows/Linux
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cd ..

# Cloud Functions Shared
cd functions/shared
pip install -r requirements.txt
cd ../..

# Individual Cloud Function
cd functions/fastmail_to_notion
pip install -r requirements.txt
cd ../..
```

#### Node.js (Auth Service)

```bash
cd auth-service
npm install
cd ..
```

#### Frontend (when you create it)

```bash
cd frontend
npm install
cd ..
```

### 5. Set Up Database Schema

We'll need to create the database tables. For now, you can run this SQL manually or wait for Alembic migrations:

```bash
# Connect to PostgreSQL
docker exec -it ptaskman-postgres psql -U ptaskman_user -d ptaskman

# Run the schema from database/schema.sql (once created)
# Or manually create the tables needed for Better Auth and job tracking
```

## Running Services Locally

You'll need 4-5 terminal windows to run all services:

### Terminal 1: PostgreSQL (already running via Docker)

```bash
docker-compose up
```

### Terminal 2: Better Auth Service

```bash
cd auth-service
npm run dev
```

Service runs on: `http://localhost:3001`

### Terminal 3: FastAPI Backend

```bash
cd backend
source venv/bin/activate  # Activate virtual environment
uvicorn main:app --reload --port 8000
```

API runs on: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

### Terminal 4: Cloud Function (example: fastmail_to_notion)

```bash
cd functions/fastmail_to_notion
source ../../backend/venv/bin/activate  # Or create separate venv
functions-framework --target=main --debug --port=8080
```

Function runs on: `http://localhost:8080`

Test it:
```bash
curl http://localhost:8080
```

### Terminal 5: Frontend (when created)

```bash
cd frontend
npm run dev
```

Dashboard runs on: `http://localhost:5173`

## Quick Start with Makefile

Alternatively, use the Makefile for convenience:

```bash
# One-time setup
make setup

# Start development (then manually start services in separate terminals)
make dev-start

# Run database migrations
make db-migrate

# Run tests
make test

# Clean build artifacts
make clean
```

## Testing the System

### 1. Test Better Auth Service

```bash
# Health check
curl http://localhost:3001/health

# Sign up a user (needs ALLOW_SIGN_UP=true in auth-service/.env.local)
curl -X POST http://localhost:3001/api/auth/sign-up/email \
  -H "Content-Type: application/json" \
  -d '{"name":"Test User","email":"test@example.com","password":"password123"}'

# Sign in and keep the session token
TOKEN=$(curl -s -D - -o /dev/null -X POST http://localhost:3001/api/auth/sign-in/email \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"password123"}' \
  | tr -d '\r' | awk 'tolower($1)=="set-auth-token:" {print $2}')
```

### 2. Test FastAPI Backend

```bash
# Health check
curl http://localhost:8000/health

# Get job stats (should return empty initially)
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/jobs/stats/overview
```

### 3. Test Cloud Function

```bash
# Trigger fastmail_to_notion sync
curl http://localhost:8080

# Check the response and logs
```

### 4. Verify Database

```bash
# Connect to PostgreSQL
docker exec -it ptaskman-postgres psql -U ptaskman_user -d ptaskman

# Check tables
\dt

# View job runs
SELECT * FROM job_runs;

# View Better Auth users
SELECT * FROM "user";
```

## Development Tips

### Secret Management

**Local Development:**
- All secrets in `.env.local` files (gitignored)
- Never commit these files!

**Production:**
- Use Google Cloud Secret Manager
- The code automatically detects `ENVIRONMENT=production` and uses Secret Manager

### Database Changes

1. Make changes to models in `/backend/app/models/`
2. Create Alembic migration:
   ```bash
   cd database
   alembic revision --autogenerate -m "Description of changes"
   alembic upgrade head
   ```

### Adding New Cloud Functions

1. Copy the structure from `functions/fastmail_to_notion/`
2. Update `main.py` with your sync logic
3. Add client methods to `functions/shared/clients/` if needed
4. Add environment variables to `.env.example`
5. Test locally with `functions-framework`

### API Development

1. Add models to `/backend/app/models/`
2. Add schemas to `/backend/app/schemas/`
3. Add routes to `/backend/app/api/routes/`
4. Test at `http://localhost:8000/docs` (auto-generated Swagger docs)

## Deployment to Google Cloud

### 1. Authenticate with GCP

```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
```

### 2. Create Secrets in Secret Manager

```bash
# Run the setup script (once created)
./infrastructure/scripts/setup-secrets.sh

# Or manually:
echo -n "your_token" | gcloud secrets create FASTMAIL_API_TOKEN --data-file=-
```

### 3. Deploy Services

```bash
# Deploy a Cloud Function
cd functions/fastmail_to_notion
gcloud functions deploy fastmail-to-notion \
  --gen2 \
  --runtime=python311 \
  --region=us-central1 \
  --source=. \
  --entry-point=main \
  --trigger-http \
  --no-allow-unauthenticated \
  --set-secrets='FASTMAIL_API_TOKEN=FASTMAIL_API_TOKEN:latest'

# Deploy FastAPI Backend
cd backend
gcloud run deploy ptaskman-api \
  --source=. \
  --region=us-central1 \
  --allow-unauthenticated \
  --set-env-vars='ENVIRONMENT=production,BETTER_AUTH_URL=https://YOUR_AUTH_URL,API_CORS_ORIGINS=https://YOUR_FRONTEND_URL' \
  --set-secrets='DATABASE_URL=DATABASE_URL:latest'

# Deploy Better Auth Service
cd auth-service
gcloud run deploy ptaskman-auth \
  --source=. \
  --region=us-central1 \
  --port=3001 \
  --allow-unauthenticated \
  --set-env-vars='ENVIRONMENT=production,BETTER_AUTH_URL=https://YOUR_AUTH_URL,TRUSTED_ORIGINS=https://YOUR_FRONTEND_URL' \
  --set-secrets='DATABASE_URL=DATABASE_URL:latest,BETTER_AUTH_SECRET=BETTER_AUTH_SECRET:latest'
```

### 4. Set Up Cloud Scheduler

```bash
# Schedule fastmail_to_notion to run every 15 minutes
# Allow only the scheduler's service account to call the function (create it once)
gcloud iam service-accounts create ptaskman-scheduler
gcloud functions add-invoker-policy-binding fastmail-to-notion --region=us-central1 --member="serviceAccount:ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com"

gcloud scheduler jobs create http fastmail-to-notion-schedule \
  --location=us-central1 \
  --schedule="*/15 * * * *" \
  --uri="https://REGION-PROJECT.cloudfunctions.net/fastmail-to-notion" \
  --http-method=GET \
  --oidc-service-account-email=ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

## Troubleshooting

### PostgreSQL Connection Issues

```bash
# Check if container is running
docker-compose ps

# View logs
docker-compose logs postgres

# Restart containers
docker-compose down && docker-compose up -d
```

### Python Import Errors

Make sure you're in the correct virtual environment:
```bash
which python
# Should show path to venv/bin/python
```

### Node.js Module Not Found

```bash
cd auth-service
rm -rf node_modules package-lock.json
npm install
```

### Function Framework Issues

```bash
# Install globally if needed
pip install functions-framework

# Or use specific version
pip install functions-framework==3.5.0
```

## Next Steps

1. **Create Frontend**: Set up React dashboard with TanStack Router
2. **Build Remaining Functions**: Complete the other 4 Cloud Functions
3. **Add Authentication**: Integrate Better Auth in the dashboard
4. **Add Gamification**: Implement streaks, badges, and scoring
5. **Create Terraform Config**: Infrastructure as Code for production

## Resources

- **Project Structure**: See [PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md)
- **FastAPI Docs**: http://localhost:8000/docs (when running)
- **Better Auth Docs**: https://better-auth.com/
- **Google Cloud Console**: https://console.cloud.google.com/

## Need Help?

- Check logs: `docker-compose logs` or Cloud Logging in GCP
- Review environment variables in `.env.local` files
- Ensure all prerequisites are installed
- Verify database is running and accessible
