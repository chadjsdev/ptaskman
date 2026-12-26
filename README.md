# PTaskMan - Personal Task Manager Integration Platform

A serverless microservices platform that automates task and email synchronization between Fastmail, Notion, Sunsama, and Todoist.

**Status:** the sync functions, API and auth service are in this repo. The web dashboard is planned but not built yet.

## Architecture Overview

```
Frontend (React + TanStack Router, planned)
    ↓ (Better Auth client SDK)
Better Auth Server (Node.js on Cloud Run)
    ↓ (stores sessions in PostgreSQL)
PostgreSQL (Cloud SQL) ← shared with FastAPI
    ↑
FastAPI Backend (verifies sessions)
    ↓ (triggers)
Python Cloud Functions (Workers)
```

## Services

### 1. Cloud Functions (Python Workers)
- `fastmail_to_notion` - Syncs flagged emails to a Notion database
- `notion_email_to_task` - Turns emails marked "Create Task" in Notion into tasks
- `notion_to_sunsama_sync` - Sends Notion tasks to Sunsama by email
- `notion_to_todoist` - Syncs Notion tasks to Todoist, with Reclaim labels
- `sunsama_to_notion` - Imports Sunsama tasks into Notion

### 2. FastAPI Backend (`/backend`)
- Job orchestration and triggering
- Job status tracking and statistics
- Session verification with Better Auth
- REST API for dashboard

### 3. Better Auth Service (`/auth-service`)
- User authentication
- Session management in PostgreSQL
- OAuth integrations (if needed)

### 4. Frontend Dashboard (planned)
- Real-time job monitoring
- Manual job triggers
- Statistics and gamification
- To be built with React + TanStack Router

## Project Structure

```
ptaskman/
├── functions/              # Python Cloud Functions
│   ├── fastmail_to_notion/
│   ├── notion_email_to_task/
│   ├── notion_to_sunsama_sync/
│   ├── notion_to_todoist/
│   ├── sunsama_to_notion/
│   └── shared/            # Shared utilities
├── backend/               # FastAPI service
├── auth-service/          # Better Auth (Node.js)
├── infrastructure/        # GCP setup scripts
├── sunsama-notion-sync-main/  # Original JavaScript sync scripts
└── docs/                  # Documentation
```

## Development Setup

### Prerequisites
- Python 3.11+
- Node.js 20+
- Docker (for local PostgreSQL)
- Google Cloud SDK
- gcloud CLI authenticated

### Local Development

1. **Install dependencies**
```bash
# Install Google Cloud Functions Framework
pip install functions-framework

# Install backend dependencies
cd backend && pip install -r requirements.txt

# Install auth service dependencies
cd auth-service && npm install
```

2. **Set up local PostgreSQL**
```bash
docker-compose up -d
```

Postgres is exposed on port **5433**, to avoid clashing with a local install on 5432.

3. **Create the database tables**
```bash
# Auth tables
docker exec -i ptaskman-postgres psql -U ptaskman_user -d ptaskman < auth-service/schema.sql

# Job tracking tables (needs backend/.env.local)
cd backend
python -c "from app.core.database import Base, engine; import app.models.job; Base.metadata.create_all(engine)"
```

4. **Start services locally**
```bash
# Terminal 1: Run Cloud Function locally
cd functions/fastmail_to_notion
functions-framework --target=main --debug

# Terminal 2: Run FastAPI backend
cd backend
uvicorn main:app --reload --port 8000

# Terminal 3: Run Better Auth service
cd auth-service
npm run dev
```

### Using Google Cloud Local Emulators

The project uses Google Cloud local emulation for development:

- **Secret Manager**: Use local `.env.local` files (gitignored)
- **Cloud SQL**: Local PostgreSQL via Docker
- **Pub/Sub**: Google Cloud Pub/Sub emulator (if needed)
- **Cloud Storage**: Google Cloud Storage emulator (if needed)

## Secret Management

### Production (Google Cloud Secret Manager)
Secrets are stored in GCP Secret Manager:
- `FASTMAIL_API_TOKEN`
- `NOTION_API_TOKEN`
- `SUNSAMA_TOKEN`
- `SMTP_CREDENTIALS`
- `DATABASE_URL`
- etc.

### Local Development (`.env.local`)
Create `.env.local` files in each service directory:

```bash
# Example: functions/fastmail_to_notion/.env.local
FASTMAIL_API_TOKEN=your_token_here
NOTION_API_TOKEN=your_token_here
DATABASE_URL=postgresql://user:pass@localhost:5433/ptaskman
```

**Note**: All `.env.local` files are gitignored and never committed.

## Deployment

### Deploy Cloud Functions
```bash
cd functions/fastmail_to_notion
gcloud functions deploy fastmail-to-notion \
  --gen2 \
  --runtime=python311 \
  --region=us-central1 \
  --source=. \
  --entry-point=main \
  --trigger-http \
  --no-allow-unauthenticated \
  --set-secrets=FASTMAIL_API_TOKEN=FASTMAIL_API_TOKEN:latest,NOTION_API_TOKEN=NOTION_API_TOKEN:latest
```

### Deploy FastAPI Backend
```bash
cd backend
gcloud run deploy ptaskman-api \
  --source=. \
  --region=us-central1 \
  --allow-unauthenticated \
  --set-env-vars='ENVIRONMENT=production,BETTER_AUTH_URL=https://YOUR_AUTH_URL,API_CORS_ORIGINS=https://YOUR_FRONTEND_URL' \
  --set-secrets=DATABASE_URL=DATABASE_URL:latest
```

### Deploy Better Auth Service
```bash
cd auth-service
gcloud run deploy ptaskman-auth \
  --source=. \
  --region=us-central1 \
  --port=3001 \
  --allow-unauthenticated \
  --set-env-vars='ENVIRONMENT=production,BETTER_AUTH_URL=https://YOUR_AUTH_URL,TRUSTED_ORIGINS=https://YOUR_FRONTEND_URL' \
  --set-secrets=DATABASE_URL=DATABASE_URL:latest,BETTER_AUTH_SECRET=BETTER_AUTH_SECRET:latest
```

## Access Control

- **Cloud Functions are private.** Deploy them with `--no-allow-unauthenticated`. Cloud Scheduler calls them with a service account that has the invoker role; see [GETTING_STARTED.md](./GETTING_STARTED.md).
- **The API is reachable, but every `/api` route needs a session.** Send the token from sign-in as `Authorization: Bearer <token>`. If the auth service can't be reached, requests are refused.
- **Sign-up is closed by default**, because any account can use the API. Set `ALLOW_SIGN_UP=true` on the auth service to create your account, then remove it.
- **Known gap:** `POST /api/jobs/trigger` only calls local functions. It does not yet send the identity token that private, deployed functions require.

## Monitoring & Logging

- **Cloud Logging**: All functions and services log to Google Cloud Logging
- **Cloud Monitoring**: Dashboards for function invocations, errors, latency
- **Error Reporting**: Automatic error tracking and alerting

## Gamification Features (planned)

The dashboard will include:
- **Streak Counter**: Consecutive successful sync runs
- **Items Processed**: Total emails/tasks synced with milestone badges
- **Success Rate**: Percentage with visual health indicators
- **Automation Score**: Overall system health metric

## Contributing

Issues and pull requests are welcome. Before opening a pull request, run the tests:

```bash
cd backend && pytest
cd auth-service && npm test
```

Never commit `.env.local` files or real credentials.

## License

[MIT](./LICENSE)
