"""Permission-aware Instagram DM link drafts; no messages are sent."""
from __future__ import annotations

from urllib.parse import urlparse


def draft_dm_link(*, account_id: str, connected_account_id: str,
                  permissions: set[str], recipient_id: str,
                  message: str, link_url: str) -> dict:
    if (not isinstance(account_id, str) or not account_id.strip()
            or not isinstance(connected_account_id, str)
            or account_id != connected_account_id):
        raise PermissionError("DM must use the selected connected account")
    if not isinstance(permissions, (set, frozenset)) or "instagram_manage_messages" not in permissions:
        raise PermissionError("Required Instagram messaging permission is missing")
    if not isinstance(recipient_id, str) or not recipient_id.strip() or len(recipient_id) > 200:
        raise ValueError("A valid recipient ID is required")
    if not isinstance(message, str) or not message.strip() or len(message.strip()) > 2000:
        raise ValueError("Message must contain 1 to 2000 characters")
    if not isinstance(link_url, str) or len(link_url) > 2048:
        raise ValueError("A valid HTTPS link is required")
    parsed = urlparse(link_url.strip())
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("Only credential-free HTTPS links are allowed")
    return {
        "status": "approval_required",
        "account_id": account_id,
        "recipient_id": recipient_id.strip(),
        "message_text": message.strip(),
        "link_url": link_url.strip(),
        "send_enabled": False,
        "note": "Draft only. No API request is made; review platform messaging window and permissions before any send.",
    }
