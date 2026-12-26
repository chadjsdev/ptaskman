# Notion Email to Task Converter

Converts emails in Notion Emails database to tasks in Notion Tasks database when marked with "Create Task" checkbox.

## How It Works

1. **Watches for emails** marked with `Create Task = checked` AND `Task Created = unchecked`
2. **Generates smart snippet** with Who/What/When format:
   ```
   **Who:** sender@example.com
   **What:** [Extracted action from email]
   **When:** MM/DD/YYYY (if due date found)
   
   **Original Email:**
   [Email preview]
   ```
3. **Creates task** in Notion Tasks database with all relevant fields
4. **Links task to email** via Email Link relation
5. **Updates email** to mark `Task Created = checked` and `Create Task = unchecked`
6. **Adds task link** to email's "Linked Tasks" relation

## Workflow

1. **Fastmail → Notion Emails** (via `fastmail_to_notion` function)
   - Flagged emails sync to Emails database
   
2. **Triage in Notion**
   - Review emails
   - Check "Create Task" box on emails that need action
   
3. **Run this function**
   - Automatically converts emails to tasks
   - Generates smart snippets
   - Links email ↔ task
   
4. **Work in Notion Tasks**
   - Tasks appear in your Tasks database
   - Can sync to Sunsama (separate function)

## Environment Variables

```bash
NOTION_API_TOKEN=your_notion_token
NOTION_EMAILS_DATABASE_ID=your_emails_db_id
NOTION_TASKS_DATABASE_ID=your_tasks_db_id
DATABASE_URL=postgresql://...
```

## Fields Copied from Email to Task

- **Task (title):** Email subject
- **Snippet:** Smart formatted snippet (Who/What/When)
- **Sender:** Email sender
- **Due Date:** Extracted due date (if available)
- **Priority:** Priority from email (if set)
- **Message ID:** Email message ID
- **Full HTML URL:** Link to email in Fastmail
- **Received At:** When email was received
- **Email Link (relation):** Link back to original email
- **Source:** Set to "Email"
- **Processed:** Set to false (ready to work on)
- **Sync to Sunsama:** Set to false (can enable later)

## Running Locally

```bash
cd functions/notion_email_to_task
source venv/bin/activate
functions-framework --target=main --port=8082 --debug

# Test it
curl http://localhost:8082
```

## Deployment

```bash
gcloud functions deploy notion-email-to-task \
  --gen2 \
  --runtime=python311 \
  --region=us-central1 \
  --source=. \
  --entry-point=main \
  --trigger-http \
  --no-allow-unauthenticated \
  --set-secrets='NOTION_API_TOKEN=NOTION_API_TOKEN:latest,NOTION_EMAILS_DATABASE_ID=NOTION_EMAILS_DATABASE_ID:latest,NOTION_TASKS_DATABASE_ID=NOTION_TASKS_DATABASE_ID:latest,DATABASE_URL=DATABASE_URL:latest'
```

## Scheduling

Run every 5 minutes to check for new emails marked for conversion:

```bash
# Allow only the scheduler's service account to call the function (create it once)
gcloud iam service-accounts create ptaskman-scheduler
gcloud functions add-invoker-policy-binding notion-email-to-task --region=us-central1 --member="serviceAccount:ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com"

gcloud scheduler jobs create http notion-email-to-task-schedule \
  --location=us-central1 \
  --schedule="*/5 * * * *" \
  --uri="https://us-central1-YOUR_PROJECT.cloudfunctions.net/notion-email-to-task" \
  --http-method=GET \
  --oidc-service-account-email=ptaskman-scheduler@YOUR_PROJECT_ID.iam.gserviceaccount.com
```
