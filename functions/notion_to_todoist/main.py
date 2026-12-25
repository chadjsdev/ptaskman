"""
Cloud Function: Notion to Todoist Sync
Syncs tasks from Notion to Todoist with priority and Reclaim labels.

Notion Fields Expected:
- "Sync to Todoist" (checkbox): Trigger sync when checked
- "Synced to Todoist?" (checkbox): Marks task as already synced
- "Todoist Task ID" (text): Stores Todoist task ID after sync
- "Priority" (select): P1 (Critical), P2 (High), P3 (Medium), P4 (Low)
- "Schedule Type" (select): "Work" or "Personal" - determines Reclaim label

Reclaim Labels:
- "reclaim": Tasks scheduled during Working Hours
- "reclaim_personal": Tasks scheduled during Personal Hours
"""

import functions_framework
import logging
from datetime import datetime
from typing import Optional, List
import asyncio

# Import shared modules (copied locally for Cloud Functions deployment)
from shared import get_secret_manager, get_db_manager, JobTracker, NoOpJobTracker
from shared.clients import NotionClient, TodoistClient

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def extract_notion_task_data(task_page: dict) -> dict:
    """
    Extract task data from Notion page properties.

    Args:
        task_page: Notion page object

    Returns:
        Dict with extracted task data
    """
    props = task_page.get('properties', {})

    # Extract title
    title_prop = props.get('Task', {}).get('title', [])
    title = title_prop[0].get('plain_text', 'Untitled Task') if title_prop else 'Untitled Task'

    # Extract notes/description
    notes_prop = props.get('Notes', {}).get('rich_text', [])
    notes = notes_prop[0].get('plain_text', '') if notes_prop else ''

    # Extract snippet (if exists)
    snippet_prop = props.get('Snippet', {}).get('rich_text', [])
    snippet = snippet_prop[0].get('plain_text', '') if snippet_prop else ''

    # Combine notes and snippet for description
    description = notes
    if snippet and snippet not in notes:
        description = f"{snippet}\n\n{notes}" if notes else snippet

    # Extract due date
    due_date_prop = props.get('Due Date', {}).get('date')
    due_date = due_date_prop.get('start') if due_date_prop else None

    # Extract priority (P1, P2, P3, P4)
    priority_prop = props.get('Priority', {}).get('select')
    priority = priority_prop.get('name') if priority_prop else None

    # Extract schedule type (Work/Personal)
    schedule_prop = props.get('Schedule Type', {}).get('select')
    schedule_type = schedule_prop.get('name') if schedule_prop else 'Work'

    # Extract channel (optional, for organization)
    channel_prop = props.get('Channel', {}).get('select')
    channel = channel_prop.get('name') if channel_prop else None

    # Extract time estimate if available (in minutes)
    duration_prop = props.get('Duration', {}).get('number')
    duration = duration_prop if duration_prop else None

    return {
        'id': task_page.get('id'),
        'title': title,
        'description': description,
        'due_date': due_date,
        'priority': priority,
        'schedule_type': schedule_type,
        'channel': channel,
        'duration': duration,
    }


def build_todoist_labels(schedule_type: str, channel: Optional[str] = None) -> List[str]:
    """
    Build list of Todoist labels for a task.

    Args:
        schedule_type: "Work" or "Personal"
        channel: Optional channel/project name

    Returns:
        List of label names
    """
    labels = []

    # Add Reclaim label based on schedule type
    is_personal = schedule_type.lower() == 'personal' if schedule_type else False
    reclaim_label = TodoistClient.get_reclaim_label(is_personal)
    labels.append(reclaim_label)

    # Optionally add channel as a label (commented out - enable if desired)
    # if channel:
    #     labels.append(channel.lower().replace(' ', '_'))

    return labels


async def sync_tasks_to_todoist(
    notion_client: NotionClient,
    todoist_client: TodoistClient,
    tasks_db_id: str,
    tracker: JobTracker,
    max_syncs: int = 20
) -> int:
    """
    Sync Notion tasks to Todoist.

    Args:
        notion_client: Notion API client
        todoist_client: Todoist API client
        tasks_db_id: Notion Tasks database ID
        tracker: Job tracker
        max_syncs: Max tasks to sync per run

    Returns:
        Number of tasks synced
    """
    # Query for tasks where "Sync to Todoist" is checked AND "Synced to Todoist?" is not checked
    filter_obj = {
        "and": [
            {
                "property": "Sync to Todoist",
                "checkbox": {
                    "equals": True
                }
            },
            {
                "property": "Synced to Todoist?",
                "checkbox": {
                    "equals": False
                }
            }
        ]
    }

    tasks = await notion_client.query_database(tasks_db_id, filter_obj)
    logger.info(f"Found {len(tasks)} tasks to sync to Todoist")

    synced_count = 0

    for task_page in tasks[:max_syncs]:
        task_data = extract_notion_task_data(task_page)
        task_id = task_data['id']
        title = task_data['title']

        try:
            # Map priority
            todoist_priority = TodoistClient.map_priority(task_data['priority'])

            # Build labels
            labels = build_todoist_labels(
                task_data['schedule_type'],
                task_data['channel']
            )

            # Format due date (Todoist expects YYYY-MM-DD)
            due_date = None
            if task_data['due_date']:
                # Handle both date and datetime formats
                if 'T' in str(task_data['due_date']):
                    due_date = task_data['due_date'].split('T')[0]
                else:
                    due_date = task_data['due_date']

            # Create task in Todoist
            todoist_task = await todoist_client.create_task(
                content=title,
                description=task_data['description'] or None,
                labels=labels,
                priority=todoist_priority,
                due_date=due_date,
                duration=task_data['duration'],
                duration_unit="minute" if task_data['duration'] else None,
            )

            todoist_task_id = todoist_task.get('id')
            logger.info(f"Created Todoist task {todoist_task_id} from Notion task {task_id} (Priority: {task_data['priority']} -> {todoist_priority}, Labels: {labels})")

            # Update Notion task: mark as synced and store Todoist ID
            update_props = {
                "Synced to Todoist?": {"checkbox": True},
                "Todoist Task ID": {
                    "rich_text": [{"text": {"content": str(todoist_task_id)}}]
                },
            }

            await notion_client.update_page(task_id, update_props)

            tracker.track_item("task", task_id, status="success")
            synced_count += 1

        except Exception as e:
            logger.error(f"Failed to sync task {task_id}: {e}")
            tracker.track_item("task", task_id, status="failed", error_message=str(e))
            continue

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
    logger.info("Starting Notion to Todoist sync")

    # Get secrets
    secret_manager = get_secret_manager()
    notion_token = secret_manager.get_secret("NOTION_API_TOKEN")
    tasks_db_id = secret_manager.get_secret("NOTION_TASKS_DATABASE_ID")
    todoist_token = secret_manager.get_secret("TODOIST_API_TOKEN")

    if not all([notion_token, tasks_db_id, todoist_token]):
        error_msg = "Missing required secrets (NOTION_API_TOKEN, NOTION_TASKS_DATABASE_ID, TODOIST_API_TOKEN)"
        logger.error(error_msg)
        return {"error": error_msg}, 500

    # Initialize clients
    notion_client = NotionClient(notion_token)
    todoist_client = TodoistClient(todoist_token)

    # Initialize job tracker (use NoOp if database not available)
    db_manager = get_db_manager()
    if db_manager:
        tracker = JobTracker(
            db_manager,
            job_type="notion_to_todoist",
            extra_data={"triggered_by": "http"}
        )
    else:
        tracker = NoOpJobTracker(job_type="notion_to_todoist")
    tracker.start()

    try:
        # Run async sync
        synced_count = asyncio.run(
            sync_tasks_to_todoist(notion_client, todoist_client, tasks_db_id, tracker)
        )

        tracker.complete_success(items_processed=synced_count)

        result = {
            "status": "success",
            "job_run_id": tracker.job_run_id,
            "tasks_synced": synced_count,
            "message": f"Successfully synced {synced_count} task(s) to Todoist"
        }

        logger.info(f"Sync completed: {synced_count} tasks synced")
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
