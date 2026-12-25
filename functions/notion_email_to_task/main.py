"""
Cloud Function: Notion Email to Task Converter
Watches for emails marked "Create Task" and converts them to tasks in Notion Tasks database.
"""

import functions_framework
import logging
from datetime import datetime
import asyncio

# Import shared modules (copied locally for Cloud Functions deployment)
from shared import get_secret_manager, get_db_manager, JobTracker, NoOpJobTracker
from shared.clients import NotionClient
from shared.task_snippet import format_task_snippet

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def convert_emails_to_tasks(
    notion_client: NotionClient,
    emails_db_id: str,
    tasks_db_id: str,
    tracker: JobTracker,
    max_conversions: int = 10
) -> int:
    """
    Convert emails marked "Create Task" to tasks in Notion.
    
    Args:
        notion_client: Notion API client
        emails_db_id: Notion Emails database ID
        tasks_db_id: Notion Tasks database ID
        tracker: Job tracker for logging
        max_conversions: Max emails to process per run
        
    Returns:
        Number of tasks created
    """
    # Query for emails where "Create Task" is checked AND "Task Created" is not checked
    filter_obj = {
        "and": [
            {
                "property": "Create Task",
                "checkbox": {
                    "equals": True
                }
            },
            {
                "property": "Task Created",
                "checkbox": {
                    "equals": False
                }
            }
        ]
    }
    
    emails = await notion_client.query_database(emails_db_id, filter_obj)
    logger.info(f"Found {len(emails)} emails marked for task creation")
    
    tasks_created = 0
    
    for email_page in emails[:max_conversions]:
        try:
            props = email_page.get('properties', {})
            email_id = email_page.get('id')
            
            # Extract email properties
            subject_prop = props.get('Subject', {}).get('title', [])
            subject = subject_prop[0].get('plain_text', 'No subject') if subject_prop else 'No subject'
            
            sender_prop = props.get('Sender', {}).get('rich_text', [])
            sender = sender_prop[0].get('plain_text', 'Unknown') if sender_prop else 'Unknown'
            
            snippet_prop = props.get('Snippet', {}).get('rich_text', [])
            snippet = snippet_prop[0].get('plain_text', '') if snippet_prop else ''
            
            due_date_prop = props.get('Due Date', {}).get('date')
            due_date = due_date_prop.get('start') if due_date_prop else None
            
            message_id_prop = props.get('Message ID', {}).get('rich_text', [])
            message_id = message_id_prop[0].get('plain_text', '') if message_id_prop else ''
            
            url_prop = props.get('Full HTML URL', {}).get('url')
            full_html_url = url_prop if url_prop else ''
            
            priority_prop = props.get('Priority', {}).get('select')
            priority = priority_prop.get('name') if priority_prop else None
            
            received_at_prop = props.get('Received At', {}).get('date')
            received_at = received_at_prop.get('start') if received_at_prop else None
            
            # Generate smart snippet
            task_snippet = format_task_snippet(sender, subject, snippet, due_date)
            
            # Build task properties
            task_properties = {
                "Task": {
                    "title": [{"text": {"content": subject}}]
                },
                "Snippet": {
                    "rich_text": [{"text": {"content": task_snippet[:2000]}}]
                },
                "Sender": {
                    "rich_text": [{"text": {"content": sender}}]
                },
                "Source": {
                    "select": {"name": "Email"}
                },
                "Processed": {
                    "checkbox": False
                },
                "Sync to Sunsama": {
                    "checkbox": False
                }
            }
            
            # Add optional fields
            if due_date:
                task_properties["Due Date"] = {"date": {"start": due_date}}
            
            if priority:
                task_properties["Priority"] = {"select": {"name": priority}}
            
            if message_id:
                task_properties["Message ID"] = {
                    "rich_text": [{"text": {"content": message_id}}]
                }
            
            if full_html_url:
                task_properties["Full HTML URL"] = {"url": full_html_url}
            
            if received_at:
                task_properties["Received At"] = {"date": {"start": received_at}}
            
            # Add email link relation
            task_properties["Email Link"] = {
                "relation": [{"id": email_id}]
            }
            
            # Build page content with snippet
            children = []
            if task_snippet:
                # Split snippet into chunks if it exceeds Notion's 2000 char limit per block
                snippet_text = task_snippet
                while snippet_text:
                    chunk = snippet_text[:2000]
                    snippet_text = snippet_text[2000:]
                    children.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [{"type": "text", "text": {"content": chunk}}]
                        }
                    })

            # Create task in Notion with page content
            task_page = await notion_client.create_page(tasks_db_id, task_properties, children=children)
            task_id = task_page.get('id')
            
            logger.info(f"✅ Created task {task_id} from email {email_id}")
            
            # Update email: mark "Task Created" as checked and uncheck "Create Task"
            email_update_props = {
                "Task Created": {"checkbox": True},
                "Create Task": {"checkbox": False}
            }
            
            # Also update the "Linked Tasks" relation to link back to the task
            email_update_props["Linked Tasks"] = {
                "relation": [{"id": task_id}]
            }
            
            await notion_client.update_page(email_id, email_update_props)
            
            tracker.track_item("email_to_task", message_id or email_id, status="success")
            tasks_created += 1
            
        except Exception as e:
            logger.error(f"❌ Failed to convert email {email_id}: {e}")
            tracker.track_item("email_to_task", message_id or email_id, status="failed", error_message=str(e))
            continue
    
    return tasks_created


@functions_framework.http
def main(request):
    """
    HTTP Cloud Function entry point.
    
    Args:
        request: HTTP request object
        
    Returns:
        HTTP response
    """
    logger.info("Starting Notion Email to Task conversion")
    
    # Get secrets
    secret_manager = get_secret_manager()
    notion_token = secret_manager.get_secret("NOTION_API_TOKEN")
    emails_db_id = secret_manager.get_secret("NOTION_EMAILS_DATABASE_ID")
    tasks_db_id = secret_manager.get_secret("NOTION_TASKS_DATABASE_ID")
    
    if not all([notion_token, emails_db_id, tasks_db_id]):
        error_msg = "Missing required secrets: NOTION_API_TOKEN, NOTION_EMAILS_DATABASE_ID, or NOTION_TASKS_DATABASE_ID"
        logger.error(error_msg)
        return {"error": error_msg}, 500
    
    # Initialize client
    notion_client = NotionClient(notion_token)
    
    # Initialize job tracker (use NoOp if database not available)
    db_manager = get_db_manager()
    if db_manager:
        tracker = JobTracker(
            db_manager,
            job_type="notion_email_to_task",
            extra_data={"triggered_by": "http"}
        )
    else:
        tracker = NoOpJobTracker(job_type="notion_email_to_task")
    tracker.start()
    
    try:
        # Run async conversion
        tasks_created = asyncio.run(
            convert_emails_to_tasks(notion_client, emails_db_id, tasks_db_id, tracker)
        )
        
        tracker.complete_success(items_processed=tasks_created)
        
        result = {
            "status": "success",
            "job_run_id": tracker.job_run_id,
            "tasks_created": tasks_created,
            "message": f"Successfully created {tasks_created} task(s) from emails"
        }
        
        logger.info(f"Conversion completed: {tasks_created} tasks created")
        return result, 200
        
    except Exception as e:
        error_msg = f"Conversion failed: {str(e)}"
        logger.exception(error_msg)
        tracker.complete_failure(error_msg)
        
        return {
            "status": "error",
            "job_run_id": tracker.job_run_id,
            "error": error_msg
        }, 500
