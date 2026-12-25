#!/bin/bash
# Setup Google Cloud Secrets for PTaskMan
# This script creates all required secrets in Google Cloud Secret Manager

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}=== PTaskMan Secret Manager Setup ===${NC}\n"

# Check if gcloud is installed
if ! command -v gcloud &> /dev/null; then
    echo -e "${RED}Error: gcloud CLI is not installed${NC}"
    echo "Install from: https://cloud.google.com/sdk/docs/install"
    exit 1
fi

# Get current project
PROJECT_ID=$(gcloud config get-value project 2>/dev/null)

if [ -z "$PROJECT_ID" ]; then
    echo -e "${RED}Error: No GCP project selected${NC}"
    echo "Run: gcloud config set project YOUR_PROJECT_ID"
    exit 1
fi

echo -e "Project: ${GREEN}$PROJECT_ID${NC}\n"

# Function to create or update a secret
create_secret() {
    local SECRET_NAME=$1
    local SECRET_DESCRIPTION=$2

    echo -e "${YELLOW}Setting up: $SECRET_NAME${NC}"
    echo "Description: $SECRET_DESCRIPTION"

    # Check if secret already exists
    if gcloud secrets describe "$SECRET_NAME" &>/dev/null; then
        echo -e "${YELLOW}Secret '$SECRET_NAME' already exists.${NC}"
        read -p "Update it? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            echo "Skipping $SECRET_NAME"
            echo
            return
        fi
    fi

    # Prompt for secret value
    read -sp "Enter value for $SECRET_NAME: " SECRET_VALUE
    echo

    if [ -z "$SECRET_VALUE" ]; then
        echo -e "${RED}Empty value, skipping...${NC}\n"
        return
    fi

    # Create or update the secret
    if gcloud secrets describe "$SECRET_NAME" &>/dev/null; then
        echo -n "$SECRET_VALUE" | gcloud secrets versions add "$SECRET_NAME" --data-file=-
        echo -e "${GREEN}✓ Updated $SECRET_NAME${NC}\n"
    else
        echo -n "$SECRET_VALUE" | gcloud secrets create "$SECRET_NAME" \
            --data-file=- \
            --replication-policy="automatic"
        echo -e "${GREEN}✓ Created $SECRET_NAME${NC}\n"
    fi
}

# Create all secrets
echo -e "${GREEN}Creating secrets...${NC}\n"

create_secret "FASTMAIL_API_TOKEN" "Fastmail JMAP API token"
create_secret "NOTION_API_TOKEN" "Notion integration token"
create_secret "NOTION_EMAILS_DATABASE_ID" "Notion emails database ID"
create_secret "NOTION_TASKS_DATABASE_ID" "Notion tasks database ID"
create_secret "SUNSAMA_TOKEN" "Sunsama API token"
create_secret "SUNSAMA_EMAIL" "Sunsama inbox email address"
create_secret "SMTP_HOST" "SMTP server hostname (e.g., smtp.fastmail.com)"
create_secret "SMTP_PORT" "SMTP port (465 or 587)"
create_secret "SMTP_USER" "SMTP username"
create_secret "SMTP_PASS" "SMTP password"
create_secret "DATABASE_URL" "PostgreSQL connection string"
create_secret "BETTER_AUTH_SECRET" "Better Auth secret key (min 32 chars)"

echo -e "${GREEN}=== Setup Complete ===${NC}\n"

echo "To list all secrets:"
echo "  gcloud secrets list"
echo
echo "To view a secret value:"
echo "  gcloud secrets versions access latest --secret=FASTMAIL_API_TOKEN"
echo
echo "To grant access to a service account:"
echo "  gcloud secrets add-iam-policy-binding FASTMAIL_API_TOKEN \\"
echo "    --member='serviceAccount:SERVICE_ACCOUNT@PROJECT.iam.gserviceaccount.com' \\"
echo "    --role='roles/secretmanager.secretAccessor'"
echo
