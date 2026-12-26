# Fastmail to Notion Sync Function

Syncs flagged emails from Fastmail to a Notion database.

## What It Does

1. Fetches emails flagged in Fastmail (last 3 days)
2. Checks Notion database for already-processed emails (by Message ID)
3. Creates new Notion pages for unprocessed emails
4. Logs all activity to PostgreSQL for dashboard tracking

## Local Development

```bash
# Copy environment template
cp .env.example .env.local

# Install dependencies
pip install -r requirements.txt

# Run locally with Functions Framework
functions-framework --target=main --debug --port=8080

# Test with curl
curl http://localhost:8080
```

## Deployment to Google Cloud

```bash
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

## Environment Variables

### Required Secrets
- `FASTMAIL_API_TOKEN` - Fastmail API token
- `NOTION_API_TOKEN` - Notion integration token
- `NOTION_EMAILS_DATABASE_ID` - Notion database ID for emails
- `DATABASE_URL` - PostgreSQL connection string

### Optional
- `ENVIRONMENT` - Set to "development" or "production" (default: development)
- `GCP_PROJECT_ID` - Google Cloud project ID (for Secret Manager)

## Notion Database Schema

Your Notion emails database should have these properties:

- **Subject** (Title)
- **Sender** (Text)
- **Received At** (Date)
- **Snippet** (Text)
- **Full HTML URL** (URL)
- **Message ID** (Text)
- **Processed** (Checkbox)
- **Attachments?** (Checkbox)

## Scheduled Execution

To run this function every 15 minutes:

```bash
# Create Cloud Scheduler job
# Allow only the scheduler's service account to call the function (create it once)
gcloud iam service-accounts create ptaskman-scheduler
gcloud functions add-invoker-policy-binding fastmail-to-notion --region=us-central1 --member="serviceAccount:ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com"

gcloud scheduler jobs create http fastmail-to-notion-schedule \
  --location=us-central1 \
  --schedule="*/15 * * * *" \
  --uri="https://us-central1-YOUR_PROJECT.cloudfunctions.net/fastmail-to-notion" \
  --http-method=GET \
  --oidc-service-account-email=ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com
```
