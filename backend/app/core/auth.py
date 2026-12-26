"""
Session authentication for API routes
"""

import logging
from typing import Any, Dict, Optional

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import get_settings

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)


async def require_session(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Dict[str, Any]:
    """
    Require a valid Better Auth session and return its user.

    Fails closed: if the auth service cannot confirm the session, access is denied.
    """
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    url = f"{get_settings().better_auth_url.rstrip('/')}/api/verify-session"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json={"sessionToken": credentials.credentials})
        if response.status_code in (400, 401):
            raise unauthorized
        response.raise_for_status()
        return response.json()["user"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
        logger.error(f"Session verification unavailable: {type(e).__name__}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service unavailable",
        )
