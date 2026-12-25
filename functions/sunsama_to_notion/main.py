"""
Cloud Function: Sunsama to Notion Sync
Syncs tasks from Sunsama to Notion Tasks database.
"""

import functions_framework
import logging
from datetime import datetime
import asyncio

# Import shared modules (copied locally for Cloud Functions deployment)
from shared import get_secret_manager, get_db_manager, JobTracker, NoOpJobTracker
from shared.clients import NotionClient, SunsamaClient

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def map_sunsama_status_to_notion(sunsama_task: dict) -> str:
    """
    Map Sunsama task state to Notion Status field.

    Args:
        sunsama_task: Normalized Sunsama task

    Returns:
        Notion status value
    """
    if sunsama_task.get('completed'):
        return "Done"
    elif sunsama_task.get('status') == "Scheduled":
        return "In Progress"
    else:
        return "Not Started"


def build_notion_task_properties(
    sunsama_task: dict,
    sunsama_task_id: str
) -> dict:
    """
    Build Notion task properties from Sunsama task.

    Focuses on essential fields: Status, Title, Notes, Due Date, Channel

    Args:
        sunsama_task: Normalized Sunsama task data
        sunsama_task_id: Sunsama task ID for tracking

    Returns:
        Notion properties dictionary
    """
    # Essential fields: Title, Notes, Due Date, Channel
    # Note: Not syncing Status as Notion Tasks DB doesn't have that field
    properties = {
        # Title
        "Task": {
            "title": [{"text": {"content": sunsama_task.get('name', 'Untitled Task')}}]
        },
        # Tracking field
        "Sunsama Task ID": {
            "rich_text": [{"text": {"content": sunsama_task_id}}]
        },
        # Sync tracking
        "Synced?": {
            "checkbox": True
        },
        "Synced At": {
            "date": {"start": datetime.utcnow().isoformat()}
        }
    }

    # Notes/Description - only add if not empty/whitespace
    notes = sunsama_task.get('notes', '').strip()
    if notes and notes != '&nbsp;':
        # Truncate to Notion's 2000 char limit for rich_text
        properties["Notes"] = {
            "rich_text": [{"text": {"content": notes[:2000]}}]
        }

    # Due Date - use due_date from normalized task
    due_date = sunsama_task.get('due_date')
    if due_date:
        # Extract just the date part if it's a full ISO datetime
        if 'T' in str(due_date):
            due_date = due_date.split('T')[0]
        properties["Due Date"] = {
            "date": {"start": due_date}
        }

    # Channel (first one only)
    channel_names = sunsama_task.get('channel_names', [])
    if channel_names:
        properties["Channel"] = {
            "select": {"name": channel_names[0]}
        }

    return properties


async def get_existing_sunsama_task_ids(notion_client: NotionClient, tasks_db_id: str) -> set:
    """
    Get all Sunsama Task IDs already in Notion to avoid duplicates.

    Args:
        notion_client: Notion API client
        tasks_db_id: Notion Tasks database ID

    Returns:
        Set of existing Sunsama Task IDs
    """
    # Query for tasks that have a Sunsama Task ID
    filter_obj = {
        "property": "Sunsama Task ID",
        "rich_text": {
            "is_not_empty": True
        }
    }

    existing_tasks = await notion_client.query_database(tasks_db_id, filter_obj)

    existing_ids = set()
    for task in existing_tasks:
        props = task.get('properties', {})
        sunsama_id_prop = props.get('Sunsama Task ID', {}).get('rich_text', [])
        if sunsama_id_prop:
            sunsama_id = sunsama_id_prop[0].get('plain_text', '')
            if sunsama_id:
                existing_ids.add(sunsama_id)

    logger.info(f"Found {len(existing_ids)} existing Sunsama tasks in Notion")
    return existing_ids


async def sync_sunsama_to_notion(
    notion_client: NotionClient,
    sunsama_client: SunsamaClient,
    tasks_db_id: str,
    tracker: JobTracker,
    max_syncs: int = 20
) -> dict:
    """
    Sync tasks from Sunsama to Notion.

    Args:
        notion_client: Notion API client
        sunsama_client: Sunsama API client
        tasks_db_id: Notion Tasks database ID
        tracker: Job tracker
        max_syncs: Max tasks to sync per run

    Returns:
        Dict with counts (created, updated, skipped)
    """
    # Get existing Sunsama task IDs in Notion
    existing_ids = await get_existing_sunsama_task_ids(notion_client, tasks_db_id)

    # Fetch tasks from Sunsama
    sunsama_tasks = await sunsama_client.get_tasks()
    logger.info(f"Fetched {len(sunsama_tasks)} tasks from Sunsama")

    created_count = 0
    skipped_count = 0

    for task in sunsama_tasks[:max_syncs]:
        try:
            # Normalize the task (async because it may fetch streams)
            normalized = await sunsama_client.normalize_task(task)
            sunsama_id = normalized.get('id')
            task_name = normalized.get('name', 'Untitled')

            if not sunsama_id:
                logger.warning("Skipping Sunsama task without ID")
                skipped_count += 1
                continue

            # Check if already exists in Notion
            if sunsama_id in existing_ids:
                logger.debug(f"Task already in Notion, skipping: {sunsama_id}")
                skipped_count += 1
                continue

            # Build properties and create in Notion
            properties = build_notion_task_properties(normalized, sunsama_id)

            await notion_client.create_page(tasks_db_id, properties)

            logger.info(f"✅ Created Notion task from Sunsama: {sunsama_id}")
            tracker.track_item("sunsama_task", sunsama_id, status="success")
            created_count += 1

        except Exception as e:
            logger.error(f"❌ Failed to sync Sunsama task {sunsama_id}: {e}")
            tracker.track_item("sunsama_task", sunsama_id, status="failed", error_message=str(e))
            continue

    return {
        "created": created_count,
        "skipped": skipped_count
    }


@functions_framework.http
def main(request):
    """
    HTTP Cloud Function entry point.

    Args:
        request: HTTP request object

    Returns:
        HTTP response
    """
    logger.info("Starting Sunsama to Notion sync")

    # Get secrets
    secret_manager = get_secret_manager()
    notion_token = secret_manager.get_secret("NOTION_API_TOKEN")
    tasks_db_id = secret_manager.get_secret("NOTION_TASKS_DATABASE_ID")
    sunsama_email = secret_manager.get_secret("SUNSAMA_LOGIN_EMAIL")
    sunsama_password = secret_manager.get_secret("SUNSAMA_LOGIN_PASSWORD")

    if not all([notion_token, tasks_db_id, sunsama_email, sunsama_password]):
        error_msg = "Missing required secrets (NOTION_API_TOKEN, NOTION_TASKS_DATABASE_ID, SUNSAMA_LOGIN_EMAIL, SUNSAMA_LOGIN_PASSWORD)"
        logger.error(error_msg)
        return {"error": error_msg}, 500

    # Initialize clients
    notion_client = NotionClient(notion_token)
    sunsama_client = SunsamaClient(email=sunsama_email, password=sunsama_password)

    # Initialize job tracker (use NoOp if database not available)
    db_manager = get_db_manager()
    if db_manager:
        tracker = JobTracker(
            db_manager,
            job_type="sunsama_to_notion",
            extra_data={"triggered_by": "http"}
        )
    else:
        tracker = NoOpJobTracker(job_type="sunsama_to_notion")
    tracker.start()

    try:
        # Run async sync
        result = asyncio.run(
            sync_sunsama_to_notion(notion_client, sunsama_client, tasks_db_id, tracker)
        )

        total_processed = result["created"] + result["skipped"]
        tracker.complete_success(items_processed=result["created"])

        response = {
            "status": "success",
            "job_run_id": tracker.job_run_id,
            "tasks_created": result["created"],
            "tasks_skipped": result["skipped"],
            "message": f"Created {result['created']} task(s), skipped {result['skipped']} existing"
        }

        logger.info(f"Sync completed: {result['created']} created, {result['skipped']} skipped")
        return response, 200

    except Exception as e:
        error_msg = f"Sync failed: {str(e)}"
        logger.exception(error_msg)
        tracker.complete_failure(error_msg)

        return {
            "status": "error",
            "job_run_id": tracker.job_run_id,
            "error": error_msg
        }, 500
