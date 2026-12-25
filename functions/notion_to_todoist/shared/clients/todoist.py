"""
Todoist API Client
Handles task creation and management via Todoist REST API v2.

API Reference: https://developer.todoist.com/rest/v2/
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
import uuid

logger = logging.getLogger(__name__)


class TodoistClient:
    """Client for Todoist REST API v2"""

    BASE_URL = "https://api.todoist.com/rest/v2"

    # Priority mapping: Notion P1-P4 to Todoist priority
    # Todoist: 1 = normal, 4 = urgent (inverted from typical P1-P4)
    PRIORITY_MAP = {
        "P1": 4,  # Critical -> Todoist urgent
        "P2": 3,  # High -> Todoist high
        "P3": 2,  # Medium -> Todoist medium
        "P4": 1,  # Low -> Todoist normal
        "Critical": 4,
        "High": 3,
        "Medium": 2,
        "Low": 1,
    }

    def __init__(self, api_token: str):
        """
        Initialize Todoist client.

        Args:
            api_token: Todoist API token from developer settings
        """
        self.api_token = api_token
        self._headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        }

    def _get_request_id(self) -> str:
        """Generate unique request ID for idempotency."""
        return str(uuid.uuid4())

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def create_task(
        self,
        content: str,
        description: Optional[str] = None,
        project_id: Optional[str] = None,
        labels: Optional[List[str]] = None,
        priority: Optional[int] = None,
        due_date: Optional[str] = None,
        due_datetime: Optional[str] = None,
        duration: Optional[int] = None,
        duration_unit: Optional[str] = "minute",
    ) -> Dict[str, Any]:
        """
        Create a new task in Todoist.

        Args:
            content: Task title/content (required)
            description: Task description (markdown supported)
            project_id: Project ID (defaults to Inbox)
            labels: List of label names (e.g., ["reclaim", "work"])
            priority: 1-4 where 4 is urgent (use map_priority for conversion)
            due_date: Due date in YYYY-MM-DD format
            due_datetime: Due datetime in RFC3339 format
            duration: Time estimate value
            duration_unit: "minute" or "day"

        Returns:
            Created task object from Todoist
        """
        payload = {"content": content}

        if description:
            payload["description"] = description
        if project_id:
            payload["project_id"] = project_id
        if labels:
            payload["labels"] = labels
        if priority:
            payload["priority"] = priority
        if due_date:
            payload["due_date"] = due_date
        if due_datetime:
            payload["due_datetime"] = due_datetime
        if duration:
            payload["duration"] = duration
            payload["duration_unit"] = duration_unit

        headers = {**self._headers, "X-Request-Id": self._get_request_id()}

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.BASE_URL}/tasks",
                headers=headers,
                json=payload,
                timeout=30.0,
            )

            if response.status_code != 200:
                logger.error(f"Failed to create task: {response.status_code}")
                response.raise_for_status()

            task = response.json()
            logger.info(f"Created Todoist task: {task.get('id')}")
            return task

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_task(self, task_id: str) -> Dict[str, Any]:
        """
        Get a task by ID.

        Args:
            task_id: Todoist task ID

        Returns:
            Task object
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_URL}/tasks/{task_id}",
                headers=self._headers,
                timeout=30.0,
            )
            response.raise_for_status()
            return response.json()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_tasks(
        self,
        project_id: Optional[str] = None,
        label: Optional[str] = None,
        filter_query: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get active tasks with optional filters.

        Args:
            project_id: Filter by project
            label: Filter by label name
            filter_query: Todoist filter query string

        Returns:
            List of task objects
        """
        params = {}
        if project_id:
            params["project_id"] = project_id
        if label:
            params["label"] = label
        if filter_query:
            params["filter"] = filter_query

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_URL}/tasks",
                headers=self._headers,
                params=params,
                timeout=30.0,
            )
            response.raise_for_status()
            return response.json()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def update_task(
        self,
        task_id: str,
        content: Optional[str] = None,
        description: Optional[str] = None,
        labels: Optional[List[str]] = None,
        priority: Optional[int] = None,
        due_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update an existing task.

        Args:
            task_id: Todoist task ID
            content: New task content
            description: New description
            labels: New labels (replaces existing)
            priority: New priority
            due_date: New due date

        Returns:
            Updated task object
        """
        payload = {}
        if content:
            payload["content"] = content
        if description is not None:
            payload["description"] = description
        if labels is not None:
            payload["labels"] = labels
        if priority:
            payload["priority"] = priority
        if due_date:
            payload["due_date"] = due_date

        headers = {**self._headers, "X-Request-Id": self._get_request_id()}

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.BASE_URL}/tasks/{task_id}",
                headers=headers,
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()
            return response.json()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def close_task(self, task_id: str) -> bool:
        """
        Mark a task as complete.

        Args:
            task_id: Todoist task ID

        Returns:
            True if successful
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.BASE_URL}/tasks/{task_id}/close",
                headers=self._headers,
                timeout=30.0,
            )

            if response.status_code == 204:
                logger.info(f"Closed Todoist task: {task_id}")
                return True

            response.raise_for_status()
            return False

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def delete_task(self, task_id: str) -> bool:
        """
        Delete a task.

        Args:
            task_id: Todoist task ID

        Returns:
            True if successful
        """
        async with httpx.AsyncClient() as client:
            response = await client.delete(
                f"{self.BASE_URL}/tasks/{task_id}",
                headers=self._headers,
                timeout=30.0,
            )

            if response.status_code == 204:
                logger.info(f"Deleted Todoist task: {task_id}")
                return True

            response.raise_for_status()
            return False

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_labels(self) -> List[Dict[str, Any]]:
        """
        Get all personal labels.

        Returns:
            List of label objects
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_URL}/labels",
                headers=self._headers,
                timeout=30.0,
            )
            response.raise_for_status()
            return response.json()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def create_label(self, name: str, color: Optional[str] = None) -> Dict[str, Any]:
        """
        Create a personal label.

        Args:
            name: Label name
            color: Label color (e.g., "berry_red", "blue")

        Returns:
            Created label object
        """
        payload = {"name": name}
        if color:
            payload["color"] = color

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.BASE_URL}/labels",
                headers=self._headers,
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()
            return response.json()

    @classmethod
    def map_priority(cls, notion_priority: Optional[str]) -> int:
        """
        Map Notion priority to Todoist priority.

        Args:
            notion_priority: Priority string from Notion (P1, P2, P3, P4 or Critical, High, Medium, Low)

        Returns:
            Todoist priority (1-4, where 4 is urgent)
        """
        if not notion_priority:
            return 1  # Default to normal

        return cls.PRIORITY_MAP.get(notion_priority, 1)

    @staticmethod
    def get_reclaim_label(is_personal: bool = False) -> str:
        """
        Get the appropriate Reclaim label.

        Args:
            is_personal: True for personal hours, False for work hours

        Returns:
            Label name for Reclaim integration
        """
        return "reclaim_personal" if is_personal else "reclaim"
