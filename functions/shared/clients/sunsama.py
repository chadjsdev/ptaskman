"""
Sunsama API Client
Handles task fetching and updating via Sunsama's API

Uses cookie-based authentication with GraphQL API.
The session token should be used as the 'sunsamaSession' cookie.
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger(__name__)


# GraphQL queries based on sunsama-api package
GET_USER_QUERY = """
query getUser {
    currentUser {
        _id
        primaryGroup {
            groupId
        }
        profile {
            timezone
        }
    }
}
"""

GET_TASKS_BY_DAY_QUERY = """
query getTasksByDay($input: TasksByDayInput!) {
    tasksByDayV2(input: $input) {
        _id
        text
        notes
        notesMarkdown
        completed
        completeOn
        dueDate
        runDate {
            startDate
            endDate
        }
        snooze {
            until
        }
        streamIds
        timeEstimate
        subtasks {
            _id
            title
            completedDate
        }
        createdAt
        lastModified
    }
}
"""

GET_TASKS_BACKLOG_QUERY = """
query getTasksBacklog($userId: String!, $groupId: String!) {
    tasksBacklog(userId: $userId, groupId: $groupId) {
        _id
        text
        notes
        notesMarkdown
        completed
        completeOn
        dueDate
        runDate {
            startDate
            endDate
        }
        snooze {
            until
        }
        streamIds
        timeEstimate
        subtasks {
            _id
            title
            completedDate
        }
        createdAt
        lastModified
    }
}
"""

GET_STREAMS_QUERY = """
query getStreamsByGroupId($groupId: String!) {
    streamsByGroupId(groupId: $groupId) {
        _id
        streamName
        color
        deleted
    }
}
"""


class SunsamaClient:
    """Client for Sunsama API and email integration"""

    BASE_URL = "https://api.sunsama.com"

    def __init__(
        self,
        api_token: Optional[str] = None,
        email: Optional[str] = None,
        password: Optional[str] = None,
        sunsama_email: Optional[str] = None,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        smtp_user: Optional[str] = None,
        smtp_pass: Optional[str] = None
    ):
        # Session token (either provided or obtained via login)
        self.session_token = api_token
        self._email = email
        self._password = password
        self._authenticated = False

        # Cached user data
        self._user_id: Optional[str] = None
        self._group_id: Optional[str] = None
        self._timezone: Optional[str] = None
        self._streams: Optional[Dict[str, str]] = None  # stream_id -> name mapping

        # SMTP configuration for sending emails to Sunsama
        self.sunsama_email = sunsama_email
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user
        self.smtp_pass = smtp_pass

    async def login(self, email: Optional[str] = None, password: Optional[str] = None) -> str:
        """
        Login to Sunsama with email and password to get session token.

        Args:
            email: Sunsama account email
            password: Sunsama account password

        Returns:
            Session token
        """
        login_email = email or self._email
        login_password = password or self._password

        if not login_email or not login_password:
            raise ValueError("Email and password are required for login")

        # Prepare form data
        form_data = {
            "email": login_email,
            "password": login_password
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.BASE_URL}/account/login/email",
                data=form_data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Origin": "https://app.sunsama.com"
                },
                follow_redirects=False,
                timeout=30.0
            )

            # Login returns 302 redirect on success with Set-Cookie header
            if response.status_code != 302:
                logger.error(f"Login failed: {response.status_code}")
                raise Exception(f"Login failed: {response.status_code}")

            # Extract session cookie
            cookies = response.cookies
            session_cookie = cookies.get("sunsamaSession")

            if not session_cookie:
                # Try from set-cookie header
                set_cookie = response.headers.get("set-cookie", "")
                if "sunsamaSession=" in set_cookie:
                    # Parse cookie value
                    for part in set_cookie.split(";"):
                        if part.strip().startswith("sunsamaSession="):
                            session_cookie = part.strip().split("=", 1)[1]
                            break

            if not session_cookie:
                raise Exception("No session cookie received from login")

            self.session_token = session_cookie
            self._authenticated = True
            logger.info("Successfully logged in to Sunsama")

            return session_cookie

    def _get_cookies(self) -> Dict[str, str]:
        """Get cookies for authenticated requests."""
        if not self.session_token:
            return {}
        return {"sunsamaSession": self.session_token}

    def _get_headers(self) -> Dict[str, str]:
        """Get headers for GraphQL requests."""
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://app.sunsama.com"
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def _graphql_request(self, query: str, variables: Optional[Dict] = None, operation_name: Optional[str] = None) -> Dict[str, Any]:
        """Make a GraphQL request to Sunsama API."""
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        if operation_name:
            payload["operationName"] = operation_name

        headers = self._get_headers()
        if operation_name:
            headers["x-gql-operation-name"] = operation_name

        async with httpx.AsyncClient(cookies=self._get_cookies()) as client:
            response = await client.post(
                f"{self.BASE_URL}/graphql",
                headers=headers,
                json=payload,
                timeout=30.0
            )

            if response.status_code != 200:
                logger.error(f"GraphQL request failed: {response.status_code}")
                response.raise_for_status()

            data = response.json()

            if "errors" in data and data["errors"]:
                error_msgs = [e.get("message", str(e)) for e in data["errors"]]
                raise Exception(f"GraphQL errors: {', '.join(error_msgs)}")

            return data

    async def _ensure_user_context(self):
        """Ensure we have user ID, group ID, and timezone."""
        if self._user_id and self._group_id:
            return

        # Auto-login if we have credentials but no session
        if not self.session_token and self._email and self._password:
            await self.login()

        if not self.session_token:
            raise Exception("Not authenticated. Call login() first or provide session token.")

        result = await self._graphql_request(GET_USER_QUERY, operation_name="getUser")
        user = result.get("data", {}).get("currentUser", {})

        self._user_id = user.get("_id")
        self._group_id = user.get("primaryGroup", {}).get("groupId")
        self._timezone = user.get("profile", {}).get("timezone", "UTC")

        logger.info("Authenticated with Sunsama")

    async def _get_streams(self) -> Dict[str, str]:
        """Get stream ID to name mapping."""
        if self._streams is not None:
            return self._streams

        await self._ensure_user_context()

        result = await self._graphql_request(
            GET_STREAMS_QUERY,
            variables={"groupId": self._group_id},
            operation_name="getStreamsByGroupId"
        )

        streams = result.get("data", {}).get("streamsByGroupId", [])
        self._streams = {s["_id"]: s["streamName"] for s in streams if not s.get("deleted")}

        logger.info(f"Loaded {len(self._streams)} streams from Sunsama")
        return self._streams

    async def get_tasks(self, days_back: int = 0, include_backlog: bool = True) -> List[Dict[str, Any]]:
        """
        Fetch tasks from Sunsama.

        Args:
            days_back: Number of days to fetch scheduled tasks for (disabled by default due to API changes)
            include_backlog: Whether to include backlog tasks

        Returns:
            List of task objects
        """
        await self._ensure_user_context()

        all_tasks = []

        # Fetch backlog tasks
        if include_backlog:
            backlog_tasks = await self.get_backlog_tasks()
            all_tasks.extend(backlog_tasks)

        # Note: tasksByDayV2 query is currently not working (TasksByDayInput type not recognized)
        # Keeping code for future reference but disabled by default
        if days_back > 0:
            today = datetime.now()
            for i in range(days_back):
                day = today - timedelta(days=i)
                day_str = day.strftime("%Y-%m-%d")
                try:
                    day_tasks = await self.get_tasks_by_day(day_str)
                    all_tasks.extend(day_tasks)
                except Exception as e:
                    logger.warning(f"Failed to fetch tasks for {day_str}: {e}")

        # Deduplicate by task ID
        seen_ids = set()
        unique_tasks = []
        for task in all_tasks:
            task_id = task.get("_id")
            if task_id and task_id not in seen_ids:
                seen_ids.add(task_id)
                unique_tasks.append(task)

        logger.info(f"Fetched {len(unique_tasks)} unique tasks from Sunsama")
        return unique_tasks

    async def get_backlog_tasks(self) -> List[Dict[str, Any]]:
        """Fetch backlog tasks from Sunsama."""
        await self._ensure_user_context()

        result = await self._graphql_request(
            GET_TASKS_BACKLOG_QUERY,
            variables={
                "userId": self._user_id,
                "groupId": self._group_id
            },
            operation_name="getTasksBacklog"
        )

        tasks = result.get("data", {}).get("tasksBacklog", [])
        logger.info(f"Fetched {len(tasks)} backlog tasks from Sunsama")
        return tasks

    async def get_tasks_by_day(self, day: str, timezone: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Fetch tasks for a specific day.

        Args:
            day: Date in YYYY-MM-DD format
            timezone: Timezone string (defaults to user's timezone)
        """
        await self._ensure_user_context()

        tz = timezone or self._timezone or "UTC"

        result = await self._graphql_request(
            GET_TASKS_BY_DAY_QUERY,
            variables={
                "input": {
                    "day": day,
                    "timezone": tz,
                    "userId": self._user_id,
                    "groupId": self._group_id
                }
            },
            operation_name="getTasksByDay"
        )

        tasks = result.get("data", {}).get("tasksByDayV2", [])
        logger.debug(f"Fetched {len(tasks)} tasks for {day}")
        return tasks

    async def update_task_text(self, task_id: str, text: str) -> Dict[str, Any]:
        """
        Update a Sunsama task's text/title.

        Args:
            task_id: ID of the task to update
            text: New task text/title

        Returns:
            Update result
        """
        mutation = """
        mutation updateTaskText($input: UpdateTaskTextInput!) {
            updateTaskText(input: $input) {
                success
            }
        }
        """

        result = await self._graphql_request(
            mutation,
            variables={
                "input": {
                    "taskId": task_id,
                    "text": text,
                    "recommendedStreamId": None,
                    "limitResponsePayload": True
                }
            },
            operation_name="updateTaskText"
        )

        logger.info(f"Updated Sunsama task text: {task_id}")
        return result.get("data", {}).get("updateTaskText", {})

    def send_email_to_sunsama(self, subject: str, html_body: str):
        """
        Send an email to Sunsama inbox (creates a task).

        Args:
            subject: Email subject (becomes task title)
            html_body: HTML content (becomes task notes)
        """
        if not all([self.smtp_host, self.smtp_port, self.smtp_user, self.smtp_pass, self.sunsama_email]):
            logger.error("SMTP configuration incomplete. Cannot send email to Sunsama.")
            raise ValueError("SMTP configuration is required to send emails to Sunsama")

        msg = MIMEMultipart("alternative")
        msg["From"] = self.smtp_user
        msg["To"] = self.sunsama_email
        msg["Subject"] = subject

        # Add HTML content
        html_part = MIMEText(html_body, "html")
        msg.attach(html_part)

        try:
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port) as server:
                server.login(self.smtp_user, self.smtp_pass)
                server.send_message(msg)

            logger.info("Sent email to Sunsama")
        except Exception as e:
            logger.error(f"Failed to send email to Sunsama: {e}")
            raise

    async def normalize_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize Sunsama task data to a consistent format.

        Args:
            task: Raw task data from Sunsama GraphQL API

        Returns:
            Normalized task dictionary
        """
        # Get stream names for channel mapping
        streams = await self._get_streams()

        # Map stream IDs to names
        stream_ids = task.get("streamIds", [])
        channel_names = [streams.get(sid, sid) for sid in stream_ids if sid]

        # Determine status based on task state
        # runDate is an object with 'startDate' and 'endDate' fields
        run_date = task.get("runDate", {})
        run_date_value = run_date.get("startDate") if isinstance(run_date, dict) else run_date

        # snooze can be None
        snooze = task.get("snooze") or {}
        snooze_until = snooze.get("until") if isinstance(snooze, dict) else None

        status = "Backlog"
        if task.get("completed"):
            status = "Completed"
        elif run_date_value or snooze_until:
            status = "Scheduled"

        # Use notesMarkdown if available, otherwise fall back to notes
        notes = task.get("notesMarkdown") or task.get("notes") or ""

        return {
            "id": task.get("_id"),
            "name": task.get("text", "Untitled"),
            "notes": notes,
            "completed": task.get("completed", False),
            "completed_on": task.get("completeOn"),
            "due_date": task.get("dueDate"),
            "run_date": run_date_value,
            "channel_names": channel_names,
            "stream_ids": stream_ids,
            "time_estimate": task.get("timeEstimate"),
            "subtasks": task.get("subtasks", []),
            "status": status,
            "created_at": task.get("createdAt"),
            "last_modified": task.get("lastModified")
        }
