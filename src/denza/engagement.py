"""Permission-aware comment reply drafts. This module never sends replies or DMs."""
from __future__ import annotations


def draft_comment_reply(comment: dict, *, account_id: str, connected_account_id: str,
                        permissions: set[str], proposed_reply: str) -> dict:
    if not account_id or account_id != connected_account_id:
        raise PermissionError("Comment must belong to the selected connected account")
    if "instagram_manage_comments" not in permissions:
        raise PermissionError("Required comment-management permission is missing")
    comment_id = str(comment.get("id", "")).strip()
    text = str(comment.get("text", "")).strip()
    if not comment_id or not text:
        raise ValueError("A comment ID and text are required")
    reply = str(proposed_reply).strip()
    if not reply or len(reply) > 2000:
        raise ValueError("Reply must contain 1 to 2000 characters")
    return {
        "status": "approval_required",
        "account_id": account_id,
        "comment_id": comment_id,
        "reply_text": reply,
        "send_enabled": False,
        "note": "Draft only. No API request is made; explicit review and platform authorization remain required.",
    }
