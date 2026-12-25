"""
Fastmail JMAP API Client
Handles email fetching via JMAP protocol
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class FastmailClient:
    """
    Client for Fastmail JMAP API

    Note: Account ID is automatically discovered from the JMAP session.
    You only need to provide the API token - no need to configure account_id separately!
    """

    def __init__(self, api_token: str, hostname: str = "api.fastmail.com"):
        self.api_token = api_token
        self.hostname = hostname
        self.session_data: Optional[Dict[str, Any]] = None
        self.api_url: Optional[str] = None
        self.account_id: Optional[str] = None  # Auto-populated by get_session()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def get_session(self) -> Dict[str, Any]:
        """
        Get JMAP session information and auto-discover account ID.

        This method fetches session details from Fastmail's JMAP endpoint and
        automatically populates self.api_url and self.account_id.

        Returns:
            JMAP session data dictionary
        """
        if self.session_data:
            return self.session_data

        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.get(
                f"https://{self.hostname}/.well-known/jmap",
                headers={"Authorization": f"Bearer {self.api_token}"}
            )
            response.raise_for_status()
            self.session_data = response.json()
            self.api_url = self.session_data["apiUrl"]
            self.account_id = self.session_data["primaryAccounts"]["urn:ietf:params:jmap:mail"]

        logger.info(f"JMAP session established. Account ID: {self.account_id}")
        return self.session_data

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def get_flagged_emails(
        self,
        since_date: datetime,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Get flagged emails since a specific date.

        Args:
            since_date: Get emails after this date
            limit: Maximum number of emails to fetch
            offset: Pagination offset

        Returns:
            List of email objects
        """
        if not self.api_url or not self.account_id:
            await self.get_session()

        # Query for email IDs
        query_body = {
            "using": ["urn:ietf:params:jmap:core", "urn:ietf:params:jmap:mail"],
            "methodCalls": [[
                "Email/query",
                {
                    "accountId": self.account_id,
                    "filter": {
                        "operator": "AND",
                        "conditions": [
                            {"after": since_date.isoformat() + 'Z'},
                            {"hasKeyword": "$flagged"}
                        ]
                    },
                    "sort": [{"property": "receivedAt", "isAscending": False}],
                    "position": offset,
                    "limit": limit
                },
                "query"
            ]]
        }

        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.post(
                self.api_url,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_token}"
                },
                json=query_body,
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            email_ids = data["methodResponses"][0][1].get("ids", [])

        if not email_ids:
            logger.info("No flagged emails found")
            return []

        # Fetch full email data
        fetch_body = {
            "using": ["urn:ietf:params:jmap:core", "urn:ietf:params:jmap:mail"],
            "methodCalls": [[
                "Email/get",
                {
                    "accountId": self.account_id,
                    "ids": email_ids,
                    "properties": [
                        "subject", "from", "receivedAt", "id",
                        "keywords", "bodyValues", "messageId",
                        "preview", "htmlBody", "textBody", "attachments"
                    ]
                },
                "fetch"
            ]]
        }

        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.post(
                self.api_url,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_token}"
                },
                json=fetch_body,
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            emails = data["methodResponses"][0][1].get("list", [])

        logger.info(f"Fetched {len(emails)} flagged emails")
        return emails

    async def get_email_body_html(self, blob_id: str) -> str:
        """
        Fetch HTML body content from a blob ID.

        Args:
            blob_id: The blob ID for the HTML content

        Returns:
            HTML content as string
        """
        if not self.account_id:
            await self.get_session()

        blob_url = f"https://{self.hostname}/download/{self.account_id}/{blob_id}/?accept=text/html"

        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.get(
                blob_url,
                headers={"Authorization": f"Bearer {self.api_token}"},
                timeout=30.0
            )
            response.raise_for_status()
            return response.text

    def normalize_email(self, email: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize email data to a consistent format.

        Args:
            email: Raw email data from JMAP

        Returns:
            Normalized email dictionary
        """
        message_id = email.get("messageId")
        if isinstance(message_id, list):
            message_id = message_id[0] if message_id else None

        return {
            "id": email.get("id"),
            "message_id": message_id,
            "subject": email.get("subject", "No subject"),
            "sender_email": email.get("from", [{}])[0].get("email", ""),
            "sender_name": email.get("from", [{}])[0].get("name", ""),
            "received_at": email.get("receivedAt"),
            "preview": email.get("preview", ""),
            "has_attachments": bool(email.get("attachments")),
            "fastmail_url": f"https://app.fastmail.com/mail/Inbox/{email.get('id')}",
        }
