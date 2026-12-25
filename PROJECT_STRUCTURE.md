# PTaskMan - Complete Project Structure

## Overview

This document describes the complete project structure for the PTaskMan serverless integration platform.

## Directory Structure

```
mail-to-task/
├── README.md                    # Main project documentation
├── PROJECT_STRUCTURE.md         # This file
├── .gitignore                   # Git ignore rules (includes .env.local)
├── .env.example                 # Environment variables template
├── docker-compose.yml           # Local PostgreSQL setup
├── Makefile                     # Development commands
│
├── functions/                   # Python Cloud Functions (Workers)
│   ├── shared/                  # Shared utilities for all functions
│   │   ├── __init__.py
│   │   ├── requirements.txt     # Shared dependencies
│   │   ├── config.py            # Secret Manager integration
│   │   ├── database.py          # Job tracking utilities
│   │   └── clients/             # API client libraries
│   │       ├── __init__.py
│   │       ├── fastmail.py      # Fastmail JMAP client
│   │       ├── notion.py        # Notion API client
│   │       └── sunsama.py       # Sunsama API client
│   │
│   ├── fastmail_to_notion/      # Sync flagged emails → Notion
│   │   ├── main.py              # Cloud Function entry point
│   │   ├── requirements.txt
│   │   ├── .env.example
│   │   └── README.md
│   │
│   ├── fastmail_to_sunsama/     # Forward flagged emails → Sunsama
│   │   └── [similar structure]
│   │
│   ├── notion_to_sunsama/       # Sync Notion tasks → Sunsama
│   │   └── [similar structure]
│   │
│   ├── sunsama_to_notion/       # Import Sunsama tasks → Notion
│   │   └── [similar structure]
│   │
│   └── notion_to_sunsama_update/# Update Sunsama from Notion changes
│       └── [similar structure]
│
├── backend/                     # FastAPI Backend Service
│   ├── main.py                  # Application entry point
│   ├── requirements.txt
│   ├── .env.example
│   ├── app/
│   │   ├── __init__.py
│   │   ├── core/
│   │   │   ├── config.py        # Settings & Secret Manager
│   │   │   └── database.py      # DB connection
│   │   ├── models/
│   │   │   └── job.py           # SQLAlchemy models
│   │   ├── schemas/
│   │   │   └── job.py           # Pydantic schemas
│   │   └── api/
│   │       └── routes/
│   │           └── jobs.py      # Job management endpoints
│   └── tests/
│
├── auth-service/                # Better Auth Service (Node.js)
│   ├── package.json
│   ├── .env.example
│   ├── README.md
│   ├── src/
│   │   ├── index.js             # Express + Better Auth setup
│   │   ├── lib/                 # Utility functions
│   │   └── routes/              # Custom auth routes
│   └── tests/
│
├── frontend/                    # React Dashboard (TanStack Router)
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── .env.example
│   ├── src/
│   │   ├── main.tsx             # Entry point
│   │   ├── routes/              # TanStack Router routes
│   │   │   ├── __root.tsx
│   │   │   ├── index.tsx
│   │   │   ├── dashboard.tsx
│   │   │   ├── jobs.$jobId.tsx
│   │   │   └── login.tsx
│   │   ├── components/          # React components
│   │   │   ├── JobStatus.tsx
│   │   │   ├── StatsCards.tsx
│   │   │   ├── JobTable.tsx
│   │   │   └── TriggerButton.tsx
│   │   ├── lib/
│   │   │   ├── auth.ts          # Better Auth client
│   │   │   └── api.ts           # API client
│   │   └── hooks/               # Custom React hooks
│   └── public/
│
├── database/                    # Database schemas & migrations
│   ├── alembic.ini              # Alembic configuration
│   ├── env.py                   # Alembic environment
│   ├── init.sql                 # Initial schema for Docker
│   ├── schema.sql               # Full schema definition
│   └── versions/                # Migration scripts
│       └── 001_initial.py
│
├── infrastructure/              # GCP Infrastructure as Code
│   ├── terraform/               # Terraform configs
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── modules/
│   │       ├── cloud_functions/
│   │       ├── cloud_run/
│   │       ├── cloud_sql/
│   │       └── secrets/
│   └── scripts/
│       ├── deploy.sh            # Deployment script
│       ├── setup-secrets.sh     # Create secrets in GCP
│       └── create-scheduler.sh  # Set up Cloud Scheduler
│
└── docs/                        # Additional documentation
    ├── ARCHITECTURE.md
    ├── API.md
    ├── DEPLOYMENT.md
    └── SECRET_MANAGEMENT.md
```

## Key Components

### 1. Cloud Functions (Python)
- **Location**: `/functions/`
- **Purpose**: Serverless workers that sync data between services
- **Technology**: Python 3.11, Functions Framework
- **Secrets**: Loaded from Google Secret Manager (production) or `.env.local` (dev)
- **Shared Code**: `/functions/shared/` contains reusable clients and utilities

### 2. FastAPI Backend
- **Location**: `/backend/`
- **Purpose**: REST API for job management, statistics, and manual triggers
- **Technology**: FastAPI, SQLAlchemy, PostgreSQL
- **Endpoints**:
  - `GET /api/jobs/status` - List job runs
  - `GET /api/jobs/{id}` - Job details
  - `GET /api/jobs/stats/overview` - Overall statistics
  - `POST /api/jobs/trigger` - Manually trigger a job

### 3. Better Auth Service
- **Location**: `/auth-service/`
- **Purpose**: User authentication and session management
- **Technology**: Node.js, Express, Better Auth, PostgreSQL
- **Features**: Email/password auth, session verification for FastAPI

### 4. Frontend Dashboard
- **Location**: `/frontend/`
- **Purpose**: Web UI for monitoring and controlling jobs
- **Technology**: React, TanStack Router, Tailwind CSS
- **Features**:
  - Real-time job status
  - Statistics visualization
  - Manual job triggers
  - Gamification (streaks, badges, scores)

### 5. Database
- **Location**: `/database/`
- **Purpose**: Schema definitions and migrations
- **Technology**: PostgreSQL, Alembic
- **Tables**:
  - `job_runs` - Job execution tracking
  - `job_items` - Individual items processed
  - `user`, `session` - Better Auth tables

### 6. Infrastructure
- **Location**: `/infrastructure/`
- **Purpose**: Infrastructure as Code for Google Cloud
- **Technology**: Terraform, Bash scripts
- **Resources**: Cloud Functions, Cloud Run, Cloud SQL, Secret Manager, Cloud Scheduler

## Secret Management

### Local Development
All services use `.env.local` files (gitignored) for local secrets:
- Copy `.env.example` to `.env.local` in each service
- Never commit `.env.local` files

### Production (Google Cloud)
Secrets are stored in Google Cloud Secret Manager:
- Accessed via `SecretManager` class in Python
- Accessed via Secret Manager client in Node.js
- Each function/service specifies required secrets in deployment

### Required Secrets
- `FASTMAIL_API_TOKEN`
- `NOTION_API_TOKEN`
- `NOTION_EMAILS_DATABASE_ID`
- `NOTION_TASKS_DATABASE_ID`
- `SUNSAMA_TOKEN`
- `SUNSAMA_EMAIL`
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`
- `DATABASE_URL`
- `BETTER_AUTH_SECRET`

## Development Workflow

1. **Setup** (one-time):
   ```bash
   make setup
   ```

2. **Start local services**:
   ```bash
   make dev-start
   # Then start each service in separate terminals
   ```

3. **Run database migrations**:
   ```bash
   make db-migrate
   ```

4. **Test locally**:
   ```bash
   make test
   ```

5. **Deploy to GCP**:
   ```bash
   make deploy
   ```

## Next Steps

The following components still need to be created:

1. **Frontend** - React dashboard with TanStack Router
2. **Database Migrations** - Alembic migration scripts
3. **Remaining Cloud Functions** - 4 more worker functions
4. **Terraform Infrastructure** - IaC for GCP resources
5. **Deployment Scripts** - Automated deployment pipeline

## References

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Better Auth Documentation](https://better-auth.com/)
- [TanStack Router](https://tanstack.com/router)
- [Google Cloud Functions](https://cloud.google.com/functions/docs)
- [Google Cloud Secret Manager](https://cloud.google.com/secret-manager/docs)
