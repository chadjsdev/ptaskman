"""
Date extraction utilities for parsing dates from email content.
"""
import re
import logging
from datetime import datetime, timedelta
from typing import Optional, List
import dateparser

logger = logging.getLogger(__name__)


def extract_dates_from_text(text: str, limit: int = 5) -> List[datetime]:
    """
    Extract dates from natural language text.
    
    Args:
        text: Text to search for dates
        limit: Maximum number of dates to return
        
    Returns:
        List of datetime objects found in the text
    """
    if not text:
        return []
    
    dates = []
    
    # Common patterns to look for
    patterns = [
        # e.g., "January 15, 2026", "Jan 15", "15 January 2026"
        r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?\b',
        # e.g., "12/15/2026", "12-15-2026", "12.15.2026"
        r'\b\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}\b',
        # e.g., "2026-01-15"
        r'\b\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2}\b',
        # e.g., "Monday, January 15", "Sunday January 15th"
        r'\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|Mon|Tue|Wed|Thu|Fri|Sat|Sun),?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2}(?:st|nd|rd|th)?\b',
        # e.g., "next Friday", "this Sunday"
        r'\b(?:next|this)\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b',
    ]
    
    # Find all potential date strings
    potential_dates = []
    for pattern in patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            potential_dates.append(match.group(0))

    # Also try parsing common relative phrases directly
    relative_phrases = [
        r'\b(?:this|next|coming)\s+(?:Sunday|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday)\b',
        r'\b(?:tomorrow)\b',
        r'\b(?:today)\b',
    ]

    for pattern in relative_phrases:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            potential_dates.append(match.group(0))

    # Parse each potential date
    for date_str in potential_dates[:limit * 2]:  # Check more than needed in case some fail
        try:
            parsed = dateparser.parse(
                date_str,
                settings={
                    'PREFER_DATES_FROM': 'future',  # Prefer future dates for events
                    'RETURN_AS_TIMEZONE_AWARE': False,
                    'RELATIVE_BASE': datetime.now(),
                    'PREFER_DAY_OF_MONTH': 'first'  # For ambiguous dates
                }
            )

            if parsed and parsed not in dates:
                # Only include dates that are in the future or very recent past (within 1 day)
                if parsed >= datetime.now() - timedelta(days=1):
                    dates.append(parsed)
                    logger.debug(f"Extracted date: {date_str} -> {parsed.isoformat()}")

                    if len(dates) >= limit:
                        break
        except Exception as e:
            logger.debug(f"Failed to parse date '{date_str}': {e}")
            continue
    
    return dates


def get_earliest_future_date(text: str) -> Optional[str]:
    """
    Extract the earliest future date from text and return as ISO string.
    
    This is useful for setting due dates based on email content.
    
    Args:
        text: Text to search for dates
        
    Returns:
        ISO format date string (YYYY-MM-DD) or None if no future date found
    """
    dates = extract_dates_from_text(text, limit=5)
    
    if not dates:
        return None
    
    # Sort dates and get the earliest one
    dates.sort()
    earliest = dates[0]
    
    logger.info(f"Found earliest date: {earliest.date().isoformat()}")
    return earliest.date().isoformat()


def extract_date_from_email(email_data: dict) -> Optional[str]:
    """
    Extract a due date from email content (subject + preview/body).
    
    Args:
        email_data: Email data dictionary with subject, preview, and/or body
        
    Returns:
        ISO format date string (YYYY-MM-DD) or None
    """
    # Combine subject and preview/body for searching
    text_to_search = ""
    
    if 'subject' in email_data:
        text_to_search += email_data['subject'] + " "
    
    if 'preview' in email_data:
        text_to_search += email_data['preview'] + " "
    elif 'body' in email_data:
        # Limit body text to first 1000 chars to avoid processing too much
        text_to_search += email_data['body'][:1000]
    
    return get_earliest_future_date(text_to_search)
