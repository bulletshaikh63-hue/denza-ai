"""Permission-aware comment reply drafts. This module never sends replies or DMs."""
from __future__ import annotations

import unicodedata


def _plain_text(value: object, *, field: str, maximum: int) -> str:
    """Validate user-facing text without silently coercing arbitrary objects."""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    text = unicodedata.normalize("NFC", value).strip()
    if not text or len(text) > maximum:
        raise ValueError(f"{field} must contain 1 to {maximum} characters")
    # Reject invisible control/format characters that can spoof review content.
    # Newlines and tabs are allowed so ordinary multi-line replies remain usable.
    for char in text:
        category = unicodedata.category(char)
        if category in {"Cc", "Cf", "Cs"} and char not in {"\n", "\r", "\t"}:
            raise ValueError(f"{field} contains unsupported control characters")
    return text


def draft_comment_reply(comment: dict, *, account_id: str, connected_account_id: str,
                        permissions: set[str], proposed_reply: str) -> dict:
    if (not isinstance(account_id, str) or not account_id.strip()
            or not isinstance(connected_account_id, str)
            or account_id != connected_account_id):
        raise PermissionError("Comment must belong to the selected connected account")
    if not isinstance(permissions, (set, frozenset)) or "instagram_manage_comments" not in permissions:
        raise PermissionError("Required comment-management permission is missing")
    if not isinstance(comment, dict):
        raise ValueError("A comment object is required")
    comment_id = comment.get("id")
    if not isinstance(comment_id, str):
        raise ValueError("Comment ID must be text")
    comment_id = comment_id.strip()
    if not comment_id or len(comment_id) > 200:
        raise ValueError("A valid comment ID is required")
    comment_text = _plain_text(comment.get("text"), field="Comment text", maximum=10000)
    reply = _plain_text(proposed_reply, field="Reply", maximum=2000)
    return {
        "status": "approval_required",
        "account_id": account_id,
        "comment_id": comment_id,
        "comment_text": comment_text,
        "reply_text": reply,
        "send_enabled": False,
        "note": "Draft only. No API request is made; explicit review and platform authorization remain required.",
    }
