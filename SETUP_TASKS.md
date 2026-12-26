# Setup Tasks

This document tracks all the action items and setup tasks you need to complete for the PTaskMan project.

---

## 🔴 High Priority - Setup & Configuration

### 1. Get API Credentials
- [X] **Fastmail API Token**
  - Go to: https://app.fastmail.com/settings/security/tokens
  - Create a new API token with mail access
  - Save to: `FASTMAIL_API_TOKEN` in `.env.local` files

- [X] **Notion Integration**
  - Go to: https://www.notion.so/my-integrations
  - Create new integration called "PTaskMan"
  - Copy integration secret → `NOTION_API_TOKEN`
  - Share your Notion databases with this integration

- [X] **Notion Database IDs**
  - Open your emails database in Notion
  - Copy database ID from URL: `notion.so/.../{DATABASE_ID}?v=...`
  - Save to: `NOTION_EMAILS_DATABASE_ID`
  - Repeat for tasks database → `NOTION_TASKS_DATABASE_ID`

- [X] **Sunsama API Token**
  - Check Sunsama settings for API access
  - Get your API token
  - Save to: `SUNSAMA_TOKEN`
  - Get your Sunsama email address → `SUNSAMA_EMAIL`

- [X] **SMTP Credentials**
  - If using Fastmail: https://app.fastmail.com/settings/security/tokens
  - Create app-specific password for SMTP
  - Save: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`

### 2. Set Up Local Environment
- [X] **Install Prerequisites**
  - [X] Python 3.11+ installed (check with `python3 --version` on Mac, `python --version` on Windows/Linux)
  - [X] Node.js 20+ installed (`node --version`)
  - [X] Docker Desktop installed and running
  - [X] Google Cloud SDK installed (`gcloud --version`)
  - [X] **Mac users**: You already have Python 3.14.2 ✅

- [X] **Create Environment Files**
  ```bash
  # Copy all .env.example files to .env.local
  cp .env.example .env.local
  cp backend/.env.example backend/.env.local
  cp auth-service/.env.example auth-service/.env.local
  cp functions/fastmail_to_notion/.env.example functions/fastmail_to_notion/.env.local
  ```

- [X] **Edit Each `.env.local` File**
  - [X] Root `.env.local` - Fill in all credentials
  - [X] `backend/.env.local` - Fill in database URL and secrets
  - [X] `auth-service/.env.local` - Fill in database URL and auth secret
  - [X] `functions/fastmail_to_notion/.env.local` - Fill in API tokens

- [X] **Generate Better Auth Secret**
  ```bash
  # Run this command and save output to BETTER_AUTH_SECRET
  openssl rand -base64 32
  ```

### 3. Start Local Services
- [X] **Start PostgreSQL**
  ```bash
  docker-compose up -d
  # Verify it's running
  docker-compose ps
  ```

- [X] **Install Python Dependencies**
  ```bash
  cd backend
  python3 -m venv venv
  source venv/bin/activate  # On Windows: venv\Scripts\activate
  pip install -r requirements.txt
  cd ..

  cd functions/fastmail_to_notion
  pip install -r requirements.txt
  cd ../..
  ```

- [X] **Install Node.js Dependencies**
  ```bash
  cd auth-service
  npm install
  cd ..
  ```

- [X] **Test Local Services** (in separate terminals)
  - [X] Terminal 1: `cd backend && uvicorn main:app --reload`
  - [X] Terminal 2: `cd auth-service && npm run dev`
  - [X] Terminal 3: `cd functions/fastmail_to_notion && functions-framework --target=main --debug`
  - [X] Verify health checks:
    ```bash
    curl http://localhost:8000/health
    curl http://localhost:3001/health
    curl http://localhost:8080
    ```

---

## 🟡 Medium Priority - Google Cloud Setup

### 4. Google Cloud Configuration
- [ ] **Create GCP Project** (if not exists)
  - Go to: https://console.cloud.google.com/
  - Create new project or select existing one
  - Note the Project ID

- [X] **Authenticate with gcloud**
  ```bash
  gcloud auth login
  gcloud config set project YOUR_PROJECT_ID
  ```

- [X] **Enable Required APIs**
  ```bash
  gcloud services enable cloudfunctions.googleapis.com
  gcloud services enable run.googleapis.com
  gcloud services enable secretmanager.googleapis.com
  gcloud services enable sqladmin.googleapis.com
  gcloud services enable cloudscheduler.googleapis.com
  ```

- [X] **Create Cloud SQL Instance** (PostgreSQL)
  - Go to: https://console.cloud.google.com/sql
  - Create PostgreSQL instance
  - Choose smallest instance type (db-f1-micro for testing)
  - Note the connection details
  - Create database named: `ptaskman`
  - Create user with password

- [ ] **Set Up Secrets in Secret Manager**
  ```bash
  # Run the interactive setup script
  ./infrastructure/scripts/setup-secrets.sh

  # It will prompt you for each secret value
  # Use the same values from your local .env.local files
  ```

---

## 🟢 Low Priority - Development Tasks

### 5. Create Database Schema
- [X] **Design Notion Databases**
  - [X] Create "Emails" database in Notion with these properties:
    - Subject (Title)
    - Sender (Text)
    - Received At (Date)
    - Snippet (Text)
    - Full HTML URL (URL)
    - Message ID (Text)
    - Processed (Checkbox)
    - Attachments? (Checkbox)

  - [X] Create "Tasks" database in Notion with these properties:
    - Task (Title)
    - Status (Select: Backlog, Scheduled, Completed)
    - Priority (Select: Low, Medium, High)
    - Project (Text)
    - Due Date (Date)
    - Notes (Text)
    - Sunsama Task ID (Text)
    - Sync to Sunsama (Checkbox)
    - Synced? (Checkbox)
    - Synced At (Date)

- [X] **Create PostgreSQL Schema**
  - [X] Run database initialization (once migrations are created)
  - [X] Verify tables exist:
    ```sql
    \dt  -- List all tables
    -- Should see: job_runs, job_items, user, session, etc.
    ```

### 6. Test the System End-to-End
- [ ] **Test Fastmail → Notion Sync**
  - [ ] Flag a test email in Fastmail
  - [ ] Trigger the function: `curl http://localhost:8080`
  - [ ] Check Notion database for new page
  - [ ] Check PostgreSQL for job_run entry

- [ ] **Test API Endpoints**
  - [ ] Visit `http://localhost:8000/docs` (Swagger UI)
  - [ ] Sign in and use "Authorize" with your session token (see GETTING_STARTED.md)
  - [ ] Try `/api/jobs/stats/overview` endpoint
  - [ ] Try `/api/jobs/status` endpoint

- [ ] **Test Better Auth**
  - [ ] Sign up a test user via curl/Postman
  - [ ] Verify user appears in PostgreSQL `user` table

---

## 🔵 Optional - Advanced Setup

### 7. Deploy to Google Cloud
- [ ] **Deploy First Cloud Function**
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
    --set-secrets='FASTMAIL_API_TOKEN=FASTMAIL_API_TOKEN:latest,NOTION_API_TOKEN=NOTION_API_TOKEN:latest,NOTION_EMAILS_DATABASE_ID=NOTION_EMAILS_DATABASE_ID:latest,DATABASE_URL=DATABASE_URL:latest'
  ```

- [ ] **Deploy FastAPI Backend**
  ```bash
  cd backend
  gcloud run deploy ptaskman-api \
    --source=. \
    --region=us-central1 \
    --allow-unauthenticated \
    --set-env-vars='ENVIRONMENT=production,BETTER_AUTH_URL=https://YOUR_AUTH_URL,API_CORS_ORIGINS=https://YOUR_FRONTEND_URL' \
    --set-secrets='DATABASE_URL=DATABASE_URL:latest'
  ```

- [ ] **Deploy Better Auth Service**
  ```bash
  cd auth-service
  gcloud run deploy ptaskman-auth \
    --source=. \
    --region=us-central1 \
    --port=3001 \
    --allow-unauthenticated \
    --set-env-vars='ENVIRONMENT=production,BETTER_AUTH_URL=https://YOUR_AUTH_URL,TRUSTED_ORIGINS=https://YOUR_FRONTEND_URL' \
    --set-secrets='DATABASE_URL=DATABASE_URL:latest,BETTER_AUTH_SECRET=BETTER_AUTH_SECRET:latest'
  ```

- [ ] **Set Up Cloud Scheduler**
  ```bash
  # Allow only the scheduler's service account to call the function (create it once)
  gcloud iam service-accounts create ptaskman-scheduler
  gcloud functions add-invoker-policy-binding fastmail-to-notion --region=us-central1 --member="serviceAccount:ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com"

  gcloud scheduler jobs create http fastmail-to-notion-schedule \
    --location=us-central1 \
    --schedule="*/15 * * * *" \
    --uri="https://YOUR_FUNCTION_URL" \
    --http-method=GET \
    --oidc-service-account-email=ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com
  ```

### 8. Build Remaining Cloud Functions
- [ ] **Create `fastmail_to_sunsama/`**
  - Copy structure from `fastmail_to_notion/`
  - Update logic to send via SMTP instead of Notion
  - Test locally, then deploy

- [ ] **Create `notion_to_sunsama/`**
  - Query Notion for tasks to sync
  - Send to Sunsama via email
  - Mark as synced in Notion

- [ ] **Create `sunsama_to_notion/`**
  - Fetch tasks from Sunsama API
  - Create pages in Notion
  - Check for duplicates

- [ ] **Create `notion_to_sunsama_update/`**
  - Query Notion for updated tasks
  - Update Sunsama via GraphQL
  - Mark as synced

### 9. Create React Frontend
- [ ] **Initialize Vite Project**
  ```bash
  npm create vite@latest frontend -- --template react-ts
  cd frontend
  npm install
  ```

- [ ] **Install Dependencies**
  ```bash
  npm install @tanstack/react-router
  npm install better-auth
  npm install @tanstack/react-query
  npm install axios
  npm install recharts  # For charts
  ```

- [ ] **Set Up Routes**
  - [ ] `/` - Landing page
  - [ ] `/dashboard` - Main dashboard
  - [ ] `/jobs/:jobId` - Job details
  - [ ] `/login` - Login page

- [ ] **Build Components**
  - [ ] JobStatusCard - Show running/success/failed jobs
  - [ ] StatsOverview - Display overall statistics
  - [ ] JobTable - List recent jobs
  - [ ] TriggerButtons - Manual job triggers
  - [ ] GamificationBadges - Streaks, badges, scores

---

## 📝 Documentation Tasks

### 10. Update Documentation
- [ ] **Take Screenshots**
  - [ ] Notion databases setup
  - [ ] Local services running
  - [ ] Dashboard (once built)
  - [ ] GCP console showing deployed services

- [ ] **Create Architecture Diagram**
  - [ ] Draw or use a tool to visualize the architecture
  - [ ] Save to `docs/ARCHITECTURE.md`

- [ ] **Write Deployment Guide**
  - [ ] Document your actual deployment steps
  - [ ] Note any issues encountered
  - [ ] Save to `docs/DEPLOYMENT.md`

---

## ✅ How to Mark Tasks Complete

**In your editor:**
- Change `- [ ]` to `- [x]` when done
- Example:
  - Before: `- [ ] Install Python 3.11+`
  - After: `- [x] Install Python 3.11+`

**Track your progress:**
- Count completed tasks: `grep -c "\[x\]" SETUP_TASKS.md`
- Count remaining tasks: `grep -c "\[ \]" SETUP_TASKS.md`

---

## 🆘 Need Help?

If you get stuck on any task:

1. **Check the documentation**
   - [GETTING_STARTED.md](GETTING_STARTED.md) - Setup guide
   - [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) - File organization
   - [docs/SECRET_MANAGEMENT.md](docs/SECRET_MANAGEMENT.md) - Secret handling
   - [CLAUDE.md](CLAUDE.md) - Full session notes

2. **Common issues**
   - Database connection: Check `docker-compose ps`
   - Import errors: Verify virtual environment is activated
   - Secret not found: Check `.env.local` file exists and has the variable

3. **Check logs**
   ```bash
   # Docker logs
   docker-compose logs postgres

   # Function logs (local)
   # Output is in the terminal where you ran functions-framework

   # Cloud logs
   gcloud functions logs read fastmail-to-notion --limit=50
   ```

4. **Verify services are running**
   ```bash
   curl http://localhost:8000/health  # FastAPI
   curl http://localhost:3001/health  # Better Auth
   curl http://localhost:8080         # Cloud Function
   ```

---

**Last Updated**: 2026-01-10

**Progress**: 0 of ~60 tasks complete

Good luck! 🚀
