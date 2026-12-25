"""
Notion API Client
Handles creating and querying Notion databases
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class NotionClient:
    """Client for Notion API"""

    def __init__(self, api_token: str):
        self.api_token = api_token
        self.base_url = "https://api.notion.com/v1"
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "Notion-Version": "2022-06-28"
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def create_page(
        self,
        database_id: str,
        properties: Dict[str, Any],
        children: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Create a new page in a Notion database.

        Args:
            database_id: ID of the parent database
            properties: Page properties matching the database schema
            children: Optional page content blocks

        Returns:
            Created page object
        """
        payload = {
            "parent": {"database_id": database_id},
            "properties": properties
        }

        if children:
            payload["children"] = children

        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.post(
                f"{self.base_url}/pages",
                headers=self.headers,
                json=payload,
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()

        logger.info(f"Created Notion page: {data['id']}")
        return data

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def query_database(
        self,
        database_id: str,
        filter_obj: Optional[Dict[str, Any]] = None,
        page_size: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Query a Notion database with optional filters.

        Args:
            database_id: ID of the database to query
            filter_obj: Optional filter object
            page_size: Number of results per page

        Returns:
            List of page objects
        """
        all_results = []
        has_more = True
        start_cursor = None

        while has_more:
            payload: Dict[str, Any] = {"page_size": page_size}

            if filter_obj:
                payload["filter"] = filter_obj

            if start_cursor:
                payload["start_cursor"] = start_cursor

            async with httpx.AsyncClient(follow_redirects=True) as client:
                response = await client.post(
                    f"{self.base_url}/databases/{database_id}/query",
                    headers=self.headers,
                    json=payload,
                    timeout=30.0
                )
                response.raise_for_status()
                data = response.json()

            all_results.extend(data.get("results", []))
            has_more = data.get("has_more", False)
            start_cursor = data.get("next_cursor")

        logger.info(f"Queried Notion database: {len(all_results)} results")
        return all_results

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def update_page(
        self,
        page_id: str,
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update properties of an existing Notion page.

        Args:
            page_id: ID of the page to update
            properties: Properties to update

        Returns:
            Updated page object
        """
        payload = {"properties": properties}

        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.patch(
                f"{self.base_url}/pages/{page_id}",
                headers=self.headers,
                json=payload,
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()

        logger.info(f"Updated Notion page: {page_id}")
        return data

    def build_email_properties(
        self,
        subject: str,
        sender: str,
        received_at: str,
        snippet: str,
        fastmail_url: str,
        message_id: str,
        has_attachments: bool = False,
        due_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Build properties object for email database entry"""
        properties = {
            "Subject": {
                "title": [{"text": {"content": subject}}]
            },
            "Sender": {
                "rich_text": [{"text": {"content": sender}}]
            },
            "Received At": {
                "date": {"start": received_at}
            },
            "Snippet": {
                "rich_text": [{"text": {"content": snippet[:2000]}}]  # Notion limit
            },
            "Full HTML URL": {
                "url": fastmail_url
            },
            "Message ID": {
                "rich_text": [{"text": {"content": message_id}}]
            },
            "Processed": {
                "checkbox": True
            },
            "Attachments?": {
                "checkbox": has_attachments
            }
        }

        # Add due date if extracted from email content
        if due_date:
            properties["Due Date"] = {
                "date": {"start": due_date}
            }

        return properties

    def build_task_properties(
        self,
        title: str,
        notes: str = "",
        project: str = "",
        due_date: Optional[str] = None,
        priority: str = "",
        sunsama_task_id: Optional[str] = None,
        status: str = "Backlog",
        done: bool = False
    ) -> Dict[str, Any]:
        """Build properties object for task database entry"""
        properties: Dict[str, Any] = {
            "Task": {
                "title": [{"text": {"content": title}}]
            },
            "Status": {
                "select": {"name": status}
            },
            "Done": {
                "checkbox": done
            }
        }

        if notes:
            properties["Notes"] = {
                "rich_text": [{"text": {"content": notes[:2000]}}]
            }

        if project:
            properties["Project"] = {
                "rich_text": [{"text": {"content": project}}]
            }

        if due_date:
            properties["Due Date"] = {
                "date": {"start": due_date}
            }

        if priority:
            properties["Priority"] = {
                "select": {"name": priority}
            }

        if sunsama_task_id:
            properties["Sunsama Task ID"] = {
                "rich_text": [{"text": {"content": sunsama_task_id}}]
            }

        return properties
