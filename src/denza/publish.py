import json
import os
import time
from pathlib import Path

from .util import http_session


def has_youtube_creds() -> bool:
    return all(os.environ.get(k, "").strip() for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"))


def has_instagram_creds() -> bool:
    return all(os.environ.get(k, "").strip() for k in ("IG_ACCESS_TOKEN", "IG_USER_ID"))


def upload_release_asset(video_path: Path, job_id: str, tag: str = "denza-reels"):
    """Uploads MP4 to a GitHub Release so Instagram & dashboard get an instant public MP4 URL.
    Returns browser_download_url or None."""
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not token or not repo or "/" not in repo:
        return None
    sess = http_session()
    sess.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    api = f"https://api.github.com/repos/{repo}"
    try:
        rel_r = sess.get(f"{api}/releases/tags/{tag}", timeout=20)
        if rel_r.status_code == 404:
            rel_r = sess.post(f"{api}/releases", json={
                "tag_name": tag,
                "name": "Denza AI — Generated Reels",
                "body": "Auto-generated reels by Denza AI (MP4 storage for dashboard & Instagram Graph API).",
                "draft": False,
                "prerelease": False,
            }, timeout=20)
        rel_r.raise_for_status()
        release = rel_r.json()
        rel_id = release["id"]
        asset_name = f"{job_id}.mp4"

        existing = sess.get(f"{api}/releases/{rel_id}/assets", params={"per_page": 100}, timeout=20).json()
        for a in (existing if isinstance(existing, list) else []):
            if a.get("name") == asset_name:
                sess.delete(f"{api}/releases/assets/{a['id']}", timeout=20)

        upload_base = release["upload_url"].split("{")[0]
        with open(video_path, "rb") as f:
            up = sess.post(
                f"{upload_base}?name={asset_name}",
                headers={"Content-Type": "video/mp4"},
                data=f,
                timeout=180,
            )
        up.raise_for_status()
        return up.json().get("browser_download_url")
    except Exception as e:
        print(f"[Denza] Release upload failed: {e}")
        return None


def publish_youtube(video_path: Path, title: str, description: str, tags: list, privacy: str = "private") -> dict:
    sess = http_session()
    tok = sess.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YOUTUBE_CLIENT_ID"].strip(),
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token",
    }, timeout=30)
    tok.raise_for_status()
    access_token = tok.json()["access_token"]
    meta = {
        "snippet": {
            "title": title[:98],
            "description": description[:4900],
            "tags": [str(t)[:30] for t in (tags or [])][:15],
            "categoryId": "28",
        },
        "status": {
            "privacyStatus": privacy if privacy in ("public", "unlisted", "private") else "private",
            "selfDeclaredMadeForKids": False,
        },
    }
    init = sess.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
        },
        data=json.dumps(meta),
        timeout=30,
    )
    init.raise_for_status()
    upload_url = init.headers["Location"]
    with open(video_path, "rb") as f:
        data = f.read()
    put = sess.put(upload_url, headers={"Content-Type": "video/mp4"}, data=data, timeout=300)
    put.raise_for_status()
    vid = put.json().get("id", "")
    return {"ok": True, "platform": "youtube", "id": vid, "url": f"https://www.youtube.com/watch?v={vid}" if vid else ""}


def publish_instagram(video_url: str, caption: str) -> dict:
    sess = http_session()
    ig_id = os.environ["IG_USER_ID"].strip()
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    base = f"https://graph.facebook.com/v21.0/{ig_id}"
    r1 = sess.post(f"{base}/media", data={
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption[:2200],
        "access_token": token,
    }, timeout=40)
    r1.raise_for_status()
    creation_id = r1.json().get("id")
    if not creation_id:
        raise RuntimeError(f"Instagram container creation failed: {r1.text[:300]}")

    for _ in range(24):
        time.sleep(5)
        st = sess.get(f"https://graph.facebook.com/v21.0/{creation_id}", params={
            "fields": "status_code,status",
            "access_token": token,
        }, timeout=20)
        st.raise_for_status()
        code = st.json().get("status_code", "")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram processing failed: {st.text[:300]}")
    else:
        raise RuntimeError("Instagram media processing timed out after 120s")

    pub = sess.post(f"{base}/media_publish", data={"creation_id": creation_id, "access_token": token}, timeout=40)
    pub.raise_for_status()
    media_id = pub.json().get("id", "")
    return {"ok": True, "platform": "instagram", "id": media_id, "url": ""}
