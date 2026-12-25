"""
Cloud Function: Fastmail to Notion Sync
Fetches flagged emails from Fastmail and creates pages in Notion database.
"""

import functions_framework
import logging
from datetime import datetime, timedelta
from typing import Set
import asyncio

# Import shared modules (copied locally for Cloud Functions deployment)
from shared import get_secret_manager, get_db_manager, JobTracker, NoOpJobTracker, extract_date_from_email
from shared.clients import FastmailClient, NotionClient

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def get_processed_message_ids(
    notion_client: NotionClient,
    database_id: str,
    since_date: datetime
) -> Set[str]:
    """
    Get all message IDs already processed in Notion (to avoid duplicates).

    Args:
        notion_client: Notion API client
        database_id: Notion database ID
        since_date: Only check messages since this date

    Returns:
        Set of message IDs already in Notion
    """
    filter_obj = {
        "property": "Received At",
        "date": {
            "on_or_after": since_date.isoformat()
        }
    }

    pages = await notion_client.query_database(database_id, filter_obj)

    processed_ids = set()
    for page in pages:
        message_id_prop = page.get("properties", {}).get("Message ID", {})
        rich_text = message_id_prop.get("rich_text", [])
        if rich_text and len(rich_text) > 0:
            message_id = rich_text[0].get("plain_text")
            if message_id:
                processed_ids.add(message_id)

    logger.info(f"Found {len(processed_ids)} already processed message IDs in Notion")
    return processed_ids


async def sync_emails(
    fastmail_client: FastmailClient,
    notion_client: NotionClient,
    database_id: str,
    tracker: JobTracker,
    since_days: int = 3,
    max_emails: int = 10
) -> int:
    """
    Sync flagged emails from Fastmail to Notion.

    Args:
        fastmail_client: Fastmail API client
        notion_client: Notion API client
        database_id: Notion database ID for emails
        tracker: Job tracker for logging
        since_days: Number of days to look back
        max_emails: Maximum emails to process per run

    Returns:
        Number of emails synced
    """
    since_date = datetime.utcnow() - timedelta(days=since_days)

    # Get already processed message IDs from Notion
    processed_ids = await get_processed_message_ids(notion_client, database_id, since_date)

    # Fetch flagged emails from Fastmail
    emails = await fastmail_client.get_flagged_emails(since_date, limit=50)

    synced_count = 0

    for email in emails:
        if synced_count >= max_emails:
            logger.info(f"Reached max_emails limit ({max_emails})")
            break

        # Normalize email data
        normalized = fastmail_client.normalize_email(email)
        message_id = normalized["message_id"]

        # Skip if already processed
        if message_id and message_id in processed_ids:
            logger.debug(f"Skipping already processed email: {message_id}")
            tracker.track_item("email", message_id, status="skipped")
            continue

        # Create page in Notion
        try:
            # Extract due date from email content
            due_date = extract_date_from_email(normalized)
            if due_date:
                logger.info(f"📅 Extracted due date: {due_date} from email {message_id or normalized['id']}")

            properties = notion_client.build_email_properties(
                subject=normalized["subject"],
                sender=normalized["sender_email"],
                received_at=normalized["received_at"],
                snippet=normalized["preview"],
                fastmail_url=normalized["fastmail_url"],
                message_id=message_id or "",
                has_attachments=normalized["has_attachments"],
                due_date=due_date
            )

            # Create simple paragraph block with preview
            children = [
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [{
                            "type": "text",
                            "text": {"content": normalized["preview"][:700]}
                        }]
                    }
                }
            ]

            await notion_client.create_page(database_id, properties, children)

            logger.info(f"✅ Synced email: {message_id or normalized['id']}")
            tracker.track_item("email", message_id or normalized["id"], status="success")
            synced_count += 1

        except Exception as e:
            logger.error(f"❌ Failed to sync email {message_id}: {e}")
            tracker.track_item("email", message_id or normalized["id"], status="failed", error_message=str(e))

    return synced_count


@functions_framework.http
def main(request):
    """
    HTTP Cloud Function entry point.

    Args:
        request: HTTP request object

    Returns:
        HTTP response
    """
    logger.info("Starting Fastmail to Notion sync")

    # Get secrets
    secret_manager = get_secret_manager()
    fastmail_token = secret_manager.get_secret("FASTMAIL_API_TOKEN")
    notion_token = secret_manager.get_secret("NOTION_API_TOKEN")
    database_id = secret_manager.get_secret("NOTION_EMAILS_DATABASE_ID")

    if not all([fastmail_token, notion_token, database_id]):
        error_msg = "Missing required secrets: FASTMAIL_API_TOKEN, NOTION_API_TOKEN, or NOTION_EMAILS_DATABASE_ID"
        logger.error(error_msg)
        return {"error": error_msg}, 500

    # Initialize clients
    fastmail_client = FastmailClient(fastmail_token)
    notion_client = NotionClient(notion_token)

    # Initialize job tracker (use NoOp if database not available)
    db_manager = get_db_manager()
    if db_manager:
        tracker = JobTracker(
            db_manager,
            job_type="fastmail_to_notion",
            extra_data={"triggered_by": "http"}
        )
    else:
        tracker = NoOpJobTracker(job_type="fastmail_to_notion")
    tracker.start()

    try:
        # Run async sync
        synced_count = asyncio.run(
            sync_emails(fastmail_client, notion_client, database_id, tracker)
        )

        tracker.complete_success(items_processed=synced_count)

        result = {
            "status": "success",
            "job_run_id": tracker.job_run_id,
            "emails_synced": synced_count,
            "message": f"Successfully synced {synced_count} email(s) to Notion"
        }

        logger.info(f"Sync completed: {synced_count} emails")
        return result, 200

    except Exception as e:
        error_msg = f"Sync failed: {str(e)}"
        logger.exception(error_msg)
        tracker.complete_failure(error_msg)

        return {
            "status": "error",
            "job_run_id": tracker.job_run_id,
            "error": error_msg
        }, 500
