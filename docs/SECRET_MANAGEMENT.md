# Secret Management Guide

This document explains how PTaskMan handles sensitive credentials in development and production.

## Overview

PTaskMan uses a **dual-mode secret management** approach:

- **Development**: Secrets stored in `.env.local` files (gitignored)
- **Production**: Secrets stored in Google Cloud Secret Manager

The application automatically detects the environment and uses the appropriate method.

## Local Development Secrets

### Setup

1. Copy example files to `.env.local`:
   ```bash
   cp .env.example .env.local
   cp backend/.env.example backend/.env.local
   cp auth-service/.env.example auth-service/.env.local
   cp functions/fastmail_to_notion/.env.example functions/fastmail_to_notion/.env.local
   # Repeat for other functions
   ```

2. Edit each `.env.local` file with your actual credentials

3. **Never commit `.env.local` files** - they are automatically gitignored

### Required Secrets

#### Fastmail
- `FASTMAIL_API_TOKEN` - API token from Fastmail settings
  - Get it: https://app.fastmail.com/settings/security/tokens
  - **Note**: Account ID is automatically discovered via JMAP session - no need to configure separately

#### Notion
- `NOTION_API_TOKEN` - Integration token
  - Create: https://www.notion.so/my-integrations
- `NOTION_EMAILS_DATABASE_ID` - Database ID for emails
- `NOTION_TASKS_DATABASE_ID` - Database ID for tasks
  - Find in database URL: `notion.so/.../{database_id}?v=...`

#### Sunsama
- `SUNSAMA_TOKEN` - API token from Sunsama
- `SUNSAMA_EMAIL` - Your Sunsama email address (for email-to-task)

#### SMTP (for email sending)
- `SMTP_HOST` - SMTP server (e.g., smtp.fastmail.com)
- `SMTP_PORT` - Port (usually 465 for SSL, 587 for TLS)
- `SMTP_USER` - SMTP username
- `SMTP_PASS` - SMTP password/app password

#### Database
- `DATABASE_URL` - PostgreSQL connection string
  - Local: `postgresql://ptaskman_user:ptaskman_dev_password@localhost:5433/ptaskman`

#### Better Auth
- `BETTER_AUTH_SECRET` - Random secret key (min 32 characters)
  - Generate: `openssl rand -base64 32`

## Production Secrets (Google Cloud)

### Creating Secrets

Use the Google Cloud Console or CLI to create secrets:

#### Option 1: Using gcloud CLI

```bash
# Set your project
gcloud config set project YOUR_PROJECT_ID

# Create secrets
echo -n "your_fastmail_token" | gcloud secrets create FASTMAIL_API_TOKEN --data-file=-
echo -n "your_notion_token" | gcloud secrets create NOTION_API_TOKEN --data-file=-
echo -n "your_database_url" | gcloud secrets create DATABASE_URL --data-file=-
# ... repeat for all secrets
```

#### Option 2: Using setup script

```bash
./infrastructure/scripts/setup-secrets.sh
```

This script will prompt you for each secret value.

#### Option 3: Using Google Cloud Console

1. Go to https://console.cloud.google.com/security/secret-manager
2. Click "Create Secret"
3. Enter secret name (e.g., `FASTMAIL_API_TOKEN`)
4. Enter secret value
5. Click "Create"

### Accessing Secrets in Code

Secrets are automatically loaded based on the `ENVIRONMENT` variable:

#### Python (Cloud Functions & FastAPI)

```python
from shared import get_secret_manager

secret_manager = get_secret_manager()

# Automatically uses Secret Manager in production, .env.local in dev
fastmail_token = secret_manager.get_secret("FASTMAIL_API_TOKEN")
notion_token = secret_manager.get_secret("NOTION_API_TOKEN")
```

#### Node.js (Better Auth)

```javascript
// For production, integrate Secret Manager client
import { SecretManagerServiceClient } from '@google-cloud/secret-manager';

const client = new SecretManagerServiceClient();

async function getSecret(name) {
  if (process.env.ENVIRONMENT === 'development') {
    return process.env[name];
  }

  const [version] = await client.accessSecretVersion({
    name: `projects/${process.env.GCP_PROJECT_ID}/secrets/${name}/versions/latest`,
  });

  return version.payload.data.toString();
}
```

### Granting Access to Secrets

Cloud Functions and Cloud Run services need IAM permissions to access secrets:

```bash
# Get the service account for your function
gcloud functions describe FUNCTION_NAME --region=us-central1 --format="value(serviceConfig.serviceAccountEmail)"

# Grant Secret Accessor role
gcloud secrets add-iam-policy-binding FASTMAIL_API_TOKEN \
  --member="serviceAccount:SERVICE_ACCOUNT_EMAIL" \
  --role="roles/secretmanager.secretAccessor"
```

Or use the `--set-secrets` flag during deployment to automatically grant access:

```bash
gcloud functions deploy fastmail-to-notion \
  --gen2 \
  --runtime=python311 \
  --no-allow-unauthenticated \
  --set-secrets='FASTMAIL_API_TOKEN=FASTMAIL_API_TOKEN:latest,NOTION_API_TOKEN=NOTION_API_TOKEN:latest'
```

## Secret Rotation

### When to Rotate Secrets

- **Immediately**: If a secret is compromised
- **Regularly**: Every 90 days (best practice)
- **On departures**: When team members leave

### How to Rotate Secrets

1. **Create new version in Secret Manager**:
   ```bash
   echo -n "new_token_value" | gcloud secrets versions add FASTMAIL_API_TOKEN --data-file=-
   ```

2. **Cloud Functions/Run automatically use latest version** when restarted

3. **Update local `.env.local`** for development

4. **Invalidate old tokens** in the service (Fastmail, Notion, etc.)

## Security Best Practices

### DO ✅

- Use `.env.local` for local development
- Store production secrets in Secret Manager
- Use different credentials for dev/staging/production
- Rotate secrets regularly
- Grant least-privilege IAM permissions
- Use service accounts for Cloud Functions/Run
- Enable Secret Manager audit logging

### DON'T ❌

- Never commit secrets to Git
- Don't share secrets via email/Slack
- Don't hardcode secrets in source code
- Don't use production secrets in development
- Don't give developers direct access to production secrets
- Don't store secrets in container images

## Troubleshooting

### "Secret not found" errors

**Local development:**
- Check that `.env.local` exists
- Verify secret name matches exactly (case-sensitive)
- Ensure `ENVIRONMENT=development` is set

**Production:**
- Verify secret exists: `gcloud secrets describe SECRET_NAME`
- Check IAM permissions: `gcloud secrets get-iam-policy SECRET_NAME`
- Confirm service account has `secretmanager.secretAccessor` role

### "Permission denied" errors

Grant access to the service account:
```bash
gcloud secrets add-iam-policy-binding SECRET_NAME \
  --member="serviceAccount:YOUR_SERVICE_ACCOUNT" \
  --role="roles/secretmanager.secretAccessor"
```

### Secret values not updating

Cloud Functions cache secret values. To force update:
```bash
gcloud functions deploy FUNCTION_NAME --update-secrets=SECRET_NAME=SECRET_NAME:latest
```

## Secret Inventory

Here's a complete list of secrets used by PTaskMan:

| Secret Name | Used By | Description |
|-------------|---------|-------------|
| `FASTMAIL_API_TOKEN` | Functions | Fastmail JMAP API access |
| `NOTION_API_TOKEN` | Functions | Notion API access |
| `NOTION_EMAILS_DATABASE_ID` | fastmail_to_notion | Email database ID |
| `NOTION_TASKS_DATABASE_ID` | notion/sunsama sync | Tasks database ID |
| `SUNSAMA_TOKEN` | Functions | Sunsama API access |
| `SUNSAMA_EMAIL` | Functions | Sunsama inbox email |
| `SMTP_HOST` | Functions | SMTP server |
| `SMTP_PORT` | Functions | SMTP port |
| `SMTP_USER` | Functions | SMTP username |
| `SMTP_PASS` | Functions | SMTP password |
| `DATABASE_URL` | All services | PostgreSQL connection |
| `BETTER_AUTH_SECRET` | Auth service | Session signing key |

## References

- [Google Cloud Secret Manager Docs](https://cloud.google.com/secret-manager/docs)
- [Best Practices for Secrets](https://cloud.google.com/secret-manager/docs/best-practices)
- [Better Auth Security](https://better-auth.com/docs/concepts/security)
