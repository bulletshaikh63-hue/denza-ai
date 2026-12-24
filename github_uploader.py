#!/usr/bin/env python3
"""
Denza AI — Phone-only GitHub Uploader (zero external Python packages).

Android phone par use karne ka sabse aasan tarika:
1. Termux install karo (F-Droid se free) -> `pkg install python -y`
2. `python3 github_uploader.py --zip Denza-AI-Complete.zip`
   Script GitHub username aur Personal Access Token (classic: repo + workflow scope) maangega.
   Repo banana, saari files (.github/workflows included) push karna, aur GitHub Pages (/docs) enable karna —
   sab automatically isi script ke andar hota hai.
"""
import argparse
import base64
import getpass
import json
import os
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

SKIP_PARTS = {".git", "__pycache__", "output", ".cache", ".venv", "node_modules"}
SKIP_FILES = {".env"}


class GitHubAPI:
    def __init__(self, token: str):
        self.token = token.strip()

    def request(self, method: str, url: str, payload=None, ok_codes=(200, 201, 204)):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "Denza-Uploader/1.0",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, (json.loads(body) if body else {})
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            if e.code in ok_codes:
                return e.code, {}
            try:
                msg = json.loads(body).get("message", body[:200])
            except Exception:
                msg = body[:200]
            raise RuntimeError(f"GitHub API {method} {url} -> {e.code}: {msg}")


def collect_files(source_dir: Path) -> dict:
    files = {}
    for p in sorted(source_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(source_dir)
        parts = set(rel.parts)
        if parts & SKIP_PARTS or p.name in SKIP_FILES or p.name.endswith(".pyc"):
            continue
        if str(rel).startswith("docs/assets/videos/"):
            continue
        files[rel.as_posix()] = p
    return files


def deploy_folder(api: GitHubAPI, source_dir: Path, repo_name: str = "denza-ai", private: bool = False, owner: str = "") -> dict:
    status, me = api.request("GET", "https://api.github.com/user")
    username = owner or me.get("login")
    if not username:
        raise RuntimeError("GitHub username nahi mila — PAT check karo.")
    full_repo = f"{username}/{repo_name}"
    try:
        st, _ = api.request("GET", f"https://api.github.com/repos/{full_repo}", ok_codes=(200, 404))
    except RuntimeError:
        st = 404
    if st == 404:
        print(f"Repo banaya ja raha hai: {full_repo} ({'private' if private else 'public'})...")
        st_c, _ = api.request("POST", "https://api.github.com/user/repos", {
            "name": repo_name,
            "private": private,
            "auto_init": True,
            "description": "Denza AI — Zero-subscription autonomous reel studio",
        })
        st = st_c
    else:
        print(f"Existing repo use kar rahe hain: {full_repo}")

    # Fetch default branch info (retry briefly in case auto_init is still running)
    import time
    info = {}
    for _ in range(10):
        st_i, info = api.request("GET", f"https://api.github.com/repos/{full_repo}", ok_codes=(200, 404))
        if st_i == 200 and info.get("default_branch"):
            break
        time.sleep(2)
    branch = info.get("default_branch", "main")
    ref_url = f"https://api.github.com/repos/{full_repo}/git/ref/heads/{branch}"
    st_ref, ref = api.request("GET", ref_url, ok_codes=(200, 404))
    if st_ref == 404:
        # An existing repository can be completely empty (no branch/ref).
        # Create the first commit through Contents API, then continue with Git Data API.
        print("Empty repository detected; initial commit banaya ja raha hai...")
        api.request("PUT", f"https://api.github.com/repos/{full_repo}/contents/README.md", {
            "message": "Initialize Denza AI repository",
            "content": base64.b64encode(
                b"# Denza AI\n\nAutonomous short-video studio.\n"
            ).decode("ascii"),
            "branch": branch,
        })
        st_ref, ref = api.request("GET", ref_url, ok_codes=(200, 404))
    if st_ref != 200 or not ref.get("object", {}).get("sha"):
        raise RuntimeError(
            f"GitHub branch '{branch}' initialize nahi ho payi. "
            "Repo permissions aur default branch settings check karein."
        )
    commit_sha = ref["object"]["sha"]
    _, commit = api.request("GET", f"https://api.github.com/repos/{full_repo}/git/commits/{commit_sha}")
    base_tree = commit["tree"]["sha"]

    files = collect_files(source_dir)
    print(f"{len(files)} files upload ho rahi hain...")
    tree_items = []
    for rel, path in files.items():
        content_b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        _, blob = api.request("POST", f"https://api.github.com/repos/{full_repo}/git/blobs", {
            "content": content_b64, "encoding": "base64"
        })
        tree_items.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    print("Git tree commit ban raha hai...")
    _, new_tree = api.request("POST", f"https://api.github.com/repos/{full_repo}/git/trees", {
        "base_tree": base_tree, "tree": tree_items,
    })
    _, new_commit = api.request("POST", f"https://api.github.com/repos/{full_repo}/git/commits", {
        "message": "Deploy Denza AI studio (autopilot + Telegram remote + dashboard)",
        "tree": new_tree["sha"],
        "parents": [commit_sha],
    })
    api.request("PATCH", f"https://api.github.com/repos/{full_repo}/git/refs/heads/{branch}", {
        "sha": new_commit["sha"],
    })

    pages_url = f"https://{username.lower()}.github.io/{repo_name}/"
    pages_enabled = False
    try:
        st_p, p = api.request("POST", f"https://api.github.com/repos/{full_repo}/pages", {
            "source": {"branch": branch, "path": "/docs"},
        }, ok_codes=(200, 201, 409, 403, 422))
        pages_enabled = st_p in (200, 201, 409)
        if st_p == 409:
            api.request("PUT", f"https://api.github.com/repos/{full_repo}/pages", {
                "source": {"branch": branch, "path": "/docs"},
            }, ok_codes=(200, 204, 403))
            pages_enabled = True
    except Exception as e:
        print("Pages auto-enable note:", e)

    return {
        "repo": full_repo,
        "repo_url": f"https://github.com/{full_repo}",
        "pages_url": pages_url,
        "pages_enabled": pages_enabled,
        "branch": branch,
        "files_uploaded": len(files),
    }


def extract_zip_flat(zip_path: Path, dest: Path) -> Path:
    # Reject archive entries that would escape the extraction directory.
    root = dest.resolve()
    with zipfile.ZipFile(zip_path, "r") as z:
        for info in z.infolist():
            target = (root / info.filename).resolve()
            if target != root and root not in target.parents:
                raise RuntimeError(f"Unsafe ZIP entry path: {info.filename}")
        z.extractall(dest)
    entries = [p for p in dest.iterdir() if not p.name.startswith("__MACOSX")]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return dest


def main():
    ap = argparse.ArgumentParser(description="Upload Denza AI ZIP to GitHub from your phone")
    ap.add_argument("--zip", required=True, help="Path to Denza-AI-Complete.zip")
    ap.add_argument("--repo", default="denza-ai", help="New repo name (default denza-ai)")
    ap.add_argument("--owner", default="", help="GitHub username override (optional)")
    ap.add_argument("--private", action="store_true", help="Private repo (note: dashboard public nahi rahega)")
    ap.add_argument("--token", default="", help="GitHub PAT (ya GITHUB_TOKEN env)")
    args = ap.parse_args()

    token = args.token or os.environ.get("GITHUB_TOKEN") or getpass.getpass("GitHub Personal Access Token paste karo: ").strip()
    if not token:
        print("Token chahiye.")
        sys.exit(1)
    zip_path = Path(args.zip).resolve()
    if not zip_path.exists():
        print(f"ZIP file nahi mili: {zip_path}")
        sys.exit(1)

    api = GitHubAPI(token)
    with tempfile.TemporaryDirectory() as tmp:
        src = extract_zip_flat(zip_path, Path(tmp))
        res = deploy_folder(api, src, repo_name=args.repo, private=args.private, owner=args.owner)

    print("\n" + "=" * 56)
    print("DENZA AI UPLOAD COMPLETE!")
    print("Repo:      " + res["repo_url"])
    print("Dashboard: " + res["pages_url"] + (" (1-3 min mein live hoga)" if res["pages_enabled"] else " (Settings > Pages > main /docs enable karo)"))
    print("Files:     " + str(res["files_uploaded"]))
    print("=" * 56)
    print("\nNEXT ACCOUNT-OWNER SETUP (phone browser mein):")
    print(f"1. Secrets page: {res['repo_url']}/settings/secrets/actions")
    print("2. Add GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, and TELEGRAM_CHAT_ID directly as repository secrets.")
    print("   Optional: GROQ_API_KEY and PEXELS_API_KEY. Never put secret values in source code or chat.")
    print(f"3. Enable Actions and run 'Denza Autopilot' once in approve mode: {res['repo_url']}/actions")
    print("4. Enable GitHub Pages from branch main /docs if it was not enabled automatically.")
    print("5. A Telegram preview is sent only after valid Telegram secrets are configured and the bot has been started.")


if __name__ == "__main__":
    main()
