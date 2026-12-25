"""
Smart snippet generation for converting emails to tasks.
Extracts Who/What/When information from email content.
"""
import re
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


def extract_who(sender: str, email_body: str) -> str:
    """
    Extract the 'who' - typically the sender's email.
    
    Args:
        sender: Email sender address
        email_body: Email preview/body text
        
    Returns:
        Formatted sender information
    """
    return sender


def extract_what(subject: str, email_body: str) -> str:
    """
    Extract the main action/request from email.
    Looks for action verbs and request patterns.
    
    Args:
        subject: Email subject line
        email_body: Email preview/body text
        
    Returns:
        Brief description of what needs to be done
    """
    # Common request patterns to look for
    action_patterns = [
        (r'(?:need|want|would like)(?:\s+you)?\s+to\s+([^.!?\n]+)', 1),
        (r'(?:please|can you|could you|would you)\s+([^.!?\n]+)', 1),
        (r'(?:requesting|request)\s+(?:that\s+)?(?:you\s+)?([^.!?\n]+)', 1),
        (r'(?:schedule|book|set up|arrange)\s+(?:a\s+)?([^.!?\n]+)', 1),
        (r'(?:meeting|conference|call)\s+(?:about|regarding|for|to discuss)\s+([^.!?\n]+)', 1),
        (r'(?:reminder|reminding you)\s+(?:about|to)\s+([^.!?\n]+)', 1),
    ]
    
    combined_text = f"{subject}. {email_body[:500]}"
    
    # Try to find action pattern
    for pattern, group in action_patterns:
        match = re.search(pattern, combined_text, re.IGNORECASE)
        if match:
            action = match.group(group).strip()
            # Clean up whitespace
            action = re.sub(r'\s+', ' ', action)
            # Capitalize first letter
            action = action[0].upper() + action[1:] if action else action
            return action[:150]
    
    # Fallback: use subject
    return subject[:150]


def format_task_snippet(
    sender: str,
    subject: str,
    preview: str,
    due_date: Optional[str] = None
) -> str:
    """
    Generate a structured snippet for task creation.
    
    Format:
        **Who:** sender@example.com
        **What:** Action/request description
        **When:** MM/DD/YYYY (if due date available)
        
        **Original Email:**
        [Preview text]
    
    Args:
        sender: Email sender address
        subject: Email subject
        preview: Email preview/body
        due_date: ISO format date string (YYYY-MM-DD)
        
    Returns:
        Formatted snippet text
    """
    who = extract_who(sender, preview)
    what = extract_what(subject, preview)
    
    lines = []
    
    # Add Who
    lines.append(f"**Who:** {who}")
    
    # Add What
    lines.append(f"**What:** {what}")
    
    # Add When (if available)
    if due_date:
        try:
            from datetime import datetime
            date_obj = datetime.fromisoformat(due_date)
            formatted_date = date_obj.strftime('%m/%d/%Y')
            lines.append(f"**When:** {formatted_date}")
        except:
            lines.append(f"**When:** {due_date}")
    
    # Add original email preview
    lines.append("")
    lines.append("**Original Email:**")
    lines.append(preview[:400])
    
    snippet = "\n".join(lines)
    
    logger.info("Generated task snippet")
    
    return snippet
