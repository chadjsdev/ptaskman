"""
Cloud Function: Notion to Sunsama Sync
Syncs tasks from Notion to Sunsama when "Sync to Sunsama" is checked.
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


def build_sunsama_email_html(task_title: str, notes: str, due_date: str = None, channel: str = None) -> str:
    """
    Build HTML email body for Sunsama task.
    
    Args:
        task_title: Task title
        notes: Task notes/description
        due_date: Due date (ISO format)
        channel: Channel/project name
        
    Returns:
        HTML formatted email body
    """
    html_parts = []
    
    # Add notes/description
    if notes:
        html_parts.append(f"<p>{notes.replace(chr(10), '<br>')}</p>")
    
    # Add metadata
    html_parts.append("<hr>")
    html_parts.append("<p><small><strong>From Notion</strong></small></p>")
    
    if due_date:
        try:
            date_obj = datetime.fromisoformat(due_date)
            formatted_date = date_obj.strftime('%B %d, %Y')
            html_parts.append(f"<p><small>Due: {formatted_date}</small></p>")
        except:
            pass
    
    if channel:
        html_parts.append(f"<p><small>Channel: {channel}</small></p>")
    
    return "\n".join(html_parts)


async def sync_tasks_to_sunsama(
    notion_client: NotionClient,
    sunsama_client: SunsamaClient,
    tasks_db_id: str,
    tracker: JobTracker,
    max_syncs: int = 10
) -> int:
    """
    Sync Notion tasks to Sunsama via email.
    
    Args:
        notion_client: Notion API client
        sunsama_client: Sunsama client (for email sending)
        tasks_db_id: Notion Tasks database ID
        tracker: Job tracker
        max_syncs: Max tasks to sync per run
        
    Returns:
        Number of tasks synced
    """
    # Query for tasks where "Sync to Sunsama" is checked AND "Synced?" is not checked
    filter_obj = {
        "and": [
            {
                "property": "Sync to Sunsama",
                "checkbox": {
                    "equals": True
                }
            },
            {
                "property": "Synced?",
                "checkbox": {
                    "equals": False
                }
            }
        ]
    }
    
    tasks = await notion_client.query_database(tasks_db_id, filter_obj)
    logger.info(f"Found {len(tasks)} tasks to sync to Sunsama")
    
    synced_count = 0
    
    for task_page in tasks[:max_syncs]:
        try:
            props = task_page.get('properties', {})
            task_id = task_page.get('id')
            
            # Extract task properties
            title_prop = props.get('Task', {}).get('title', [])
            title = title_prop[0].get('plain_text', 'Untitled Task') if title_prop else 'Untitled Task'
            
            notes_prop = props.get('Notes', {}).get('rich_text', [])
            notes = notes_prop[0].get('plain_text', '') if notes_prop else ''
            
            snippet_prop = props.get('Snippet', {}).get('rich_text', [])
            snippet = snippet_prop[0].get('plain_text', '') if snippet_prop else ''
            
            # Combine notes and snippet
            combined_notes = notes
            if snippet and snippet not in notes:
                combined_notes = f"{snippet}\n\n{notes}" if notes else snippet
            
            due_date_prop = props.get('Due Date', {}).get('date')
            due_date = due_date_prop.get('start') if due_date_prop else None
            
            channel_prop = props.get('Channel', {}).get('select')
            channel = channel_prop.get('name') if channel_prop else None
            
            # Build HTML email
            html_body = build_sunsama_email_html(title, combined_notes, due_date, channel)
            
            # Send to Sunsama via email
            sunsama_client.send_email_to_sunsama(title, html_body)
            
            logger.info(f"✅ Synced task to Sunsama: {task_id}")
            
            # Update Notion task: mark as synced
            update_props = {
                "Synced?": {"checkbox": True},
                "Synced At": {"date": {"start": datetime.utcnow().isoformat()}}
            }
            
            # Optionally uncheck "Sync to Sunsama" so it doesn't sync again unless re-checked
            # update_props["Sync to Sunsama"] = {"checkbox": False}
            
            await notion_client.update_page(task_id, update_props)
            
            tracker.track_item("task_sync", task_id, status="success")
            synced_count += 1
            
        except Exception as e:
            logger.error(f"❌ Failed to sync task {task_id}: {e}")
            tracker.track_item("task_sync", task_id, status="failed", error_message=str(e))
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
    logger.info("Starting Notion to Sunsama sync")
    
    # Get secrets
    secret_manager = get_secret_manager()
    notion_token = secret_manager.get_secret("NOTION_API_TOKEN")
    tasks_db_id = secret_manager.get_secret("NOTION_TASKS_DATABASE_ID")
    sunsama_email = secret_manager.get_secret("SUNSAMA_EMAIL")
    smtp_host = secret_manager.get_secret("SMTP_HOST")
    smtp_port = int(secret_manager.get_secret("SMTP_PORT") or 465)
    smtp_user = secret_manager.get_secret("SMTP_USER")
    smtp_pass = secret_manager.get_secret("SMTP_PASS")
    
    if not all([notion_token, tasks_db_id, sunsama_email, smtp_host, smtp_user, smtp_pass]):
        error_msg = "Missing required secrets"
        logger.error(error_msg)
        return {"error": error_msg}, 500
    
    # Initialize clients
    notion_client = NotionClient(notion_token)
    sunsama_client = SunsamaClient(
        api_token="",  # Not needed for email method
        sunsama_email=sunsama_email,
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_user=smtp_user,
        smtp_pass=smtp_pass
    )
    
    # Initialize job tracker (use NoOp if database not available)
    db_manager = get_db_manager()
    if db_manager:
        tracker = JobTracker(
            db_manager,
            job_type="notion_to_sunsama",
            extra_data={"triggered_by": "http"}
        )
    else:
        tracker = NoOpJobTracker(job_type="notion_to_sunsama")
    tracker.start()
    
    try:
        # Run async sync
        synced_count = asyncio.run(
            sync_tasks_to_sunsama(notion_client, sunsama_client, tasks_db_id, tracker)
        )
        
        tracker.complete_success(items_processed=synced_count)
        
        result = {
            "status": "success",
            "job_run_id": tracker.job_run_id,
            "tasks_synced": synced_count,
            "message": f"Successfully synced {synced_count} task(s) to Sunsama"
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
