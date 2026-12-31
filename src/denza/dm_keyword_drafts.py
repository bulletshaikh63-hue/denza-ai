"""Keyword-triggered reply drafts for Ping; deliberately never sends messages."""
from __future__ import annotations

from urllib.parse import urlparse


def draft_keyword_replies(*, comments: list[dict], keyword_links: dict[str, str],
                          account_id: str, connected_account_id: str,
                          permissions: set[str]) -> list[dict]:
    """Create one review-only DM draft for each matching comment."""
    if not account_id or account_id != connected_account_id:
        raise PermissionError("Keyword replies must use the selected connected account")
    if not isinstance(permissions, (set, frozenset)) or "instagram_manage_messages" not in permissions:
        raise PermissionError("Required Instagram messaging permission is missing")
    if not isinstance(comments, list) or not isinstance(keyword_links, dict):
        raise ValueError("Comments and keyword links must be supplied as structured data")

    normalized: dict[str, str] = {}
    for keyword, link in keyword_links.items():
        key = str(keyword).strip().casefold()
        parsed = urlparse(str(link).strip())
        if not key or len(key) > 80:
            raise ValueError("Reply keywords must contain 1 to 80 characters")
        if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("Keyword links must be credential-free HTTPS URLs")
        normalized[key] = str(link).strip()

    drafts, seen = [], set()
    for comment in comments:
        if not isinstance(comment, dict):
            continue
        comment_id = str(comment.get("comment_id", "")).strip()
        recipient_id = str(comment.get("recipient_id", "")).strip()
        body = str(comment.get("text", ""))
        if not comment_id or not recipient_id or comment_id in seen:
            continue
        matched = next((key for key in normalized if key in body.casefold()), None)
        if not matched:
            continue
        seen.add(comment_id)
        drafts.append({
            "comment_id": comment_id,
            "keyword": matched,
            "account_id": account_id,
            "recipient_id": recipient_id,
            "message_text": "Thanks for your interest! Here is the resource you requested: " + normalized[matched],
            "link_url": normalized[matched],
            "status": "approval_required",
            "send_enabled": False,
        })
    return drafts
