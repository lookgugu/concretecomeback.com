#!/usr/bin/env python3
"""Pull media DM'd to @concretecomeback from one trusted account and repost it via PostEverywhere.

Reads the @concretecomeback Instagram inbox through Meta's Instagram API with
Instagram Login (graph.instagram.com, Conversations API). Only messages from
INSTAGRAM_SOURCE_USERNAME are ever staged, so a stranger's DM can never end up
on the feed. Staged items land in .agent-state/instagram-inbox/<message-id>/
and are posted only by an explicit `post` command with a caption you supply.

Environment (process env or /home/beno/.env):
  INSTAGRAM_ACCESS_TOKEN     long-lived Instagram Login token for @concretecomeback
                             (scopes: instagram_business_basic,
                             instagram_business_manage_messages). Valid 60 days;
                             run `refresh-token` at least monthly.
  INSTAGRAM_SOURCE_USERNAME  the personal account whose DMs should be reposted
  INSTAGRAM_GRAPH_VERSION    optional, default v27.0

One-time setup (Meta side, done by the account owner):
  1. developers.facebook.com > My Apps > Create app, type Business.
  2. Add the Instagram product > "API setup with Instagram login".
  3. Add @concretecomeback under "Generate access tokens", log in as it, grant
     the messaging permission, and copy the generated (long-lived) token into
     /home/beno/.env as INSTAGRAM_ACCESS_TOKEN. Standard Access is enough because
     the app only reads an account you own; no App Review needed.
  4. In the Instagram app on @concretecomeback: Settings > Messages and story
     replies > Message controls > Connected tools > "Allow access to messages" on.

Usage:
  python3 scripts/social/instagram-inbox.py whoami
  python3 scripts/social/instagram-inbox.py fetch
  python3 scripts/social/instagram-inbox.py list
  python3 scripts/social/instagram-inbox.py post <message-id> --caption-file caption.txt [--platforms instagram,x] [--dry-run]
  python3 scripts/social/instagram-inbox.py skip <message-id>
  python3 scripts/social/instagram-inbox.py refresh-token
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import mimetypes
import os
import re
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = Path("/home/beno/.env")
INBOX_DIR = REPO_ROOT / ".agent-state" / "instagram-inbox"
STATE_FILE = REPO_ROOT / ".agent-state" / "instagram-inbox-state.json"
GRAPH_HOST = "https://graph.instagram.com"
CTX = ssl.create_default_context()
MIN_CALL_GAP_S = 0.6  # Conversations API allows 2 calls/s per account
MAX_MEDIA_BYTES = 300 * 1024 * 1024

# Graph API returns error 100 for a field it does not know; try the richest
# field set first and fall back to plainer ones.
MESSAGE_FIELD_SETS = [
    "id,created_time,from,message,attachments{id,name,file_url,image_data,video_data},shares{name,description,type,url,id}",
    "id,created_time,from,message,attachments,shares",
    "id,created_time,from,message,attachments",
]

_last_call = 0.0


class GraphError(RuntimeError):
    def __init__(self, status: int, payload: dict):
        err = payload.get("error", {}) if isinstance(payload, dict) else {}
        self.status = status
        self.code = err.get("code")
        self.subcode = err.get("error_subcode")
        msg = err.get("message") or str(payload)[:300]
        super().__init__(f"Graph API HTTP {status} (code {self.code}): {msg}")


# ---------------------------------------------------------------- env / state


def read_env_var(name: str, env_path: Path = ENV_PATH) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    if env_path.exists():
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line.startswith("export "):
                line = line[len("export "):]
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, v = line.split("=", 1)
            if key.strip() == name:
                return v.strip().strip('"').strip("'")
    return ""


def require_env(name: str) -> str:
    val = read_env_var(name)
    if not val:
        raise SystemExit(f"{name} is not set (environment or {ENV_PATH}). See the setup steps in this script's docstring.")
    return val


def replace_env_line(text: str, name: str, value: str) -> str:
    """Return env-file text with NAME set to value, keeping every other line as-is."""
    pattern = re.compile(rf"^(\s*(?:export\s+)?){re.escape(name)}\s*=.*$", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(lambda m: f"{m.group(1)}{name}={value}", text, count=1)
    if text and not text.endswith("\n"):
        text += "\n"
    return text + f"{name}={value}\n"


def write_env_var(name: str, value: str, env_path: Path = ENV_PATH) -> None:
    text = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    new_text = replace_env_line(text, name, value)
    fd, tmp = tempfile.mkstemp(dir=env_path.parent, prefix=".env.", text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(new_text)
        os.chmod(tmp, 0o600)
        os.replace(tmp, env_path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"items": {}}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- Graph API


def graph_get(path: str, params: dict | None = None, *, versioned: bool = True) -> dict:
    """GET a graph.instagram.com path. The token goes in the query string, so never
    echo the URL: errors carry only Meta's error payload."""
    global _last_call
    wait = MIN_CALL_GAP_S - (time.monotonic() - _last_call)
    if wait > 0:
        time.sleep(wait)
    q = dict(params or {})
    q["access_token"] = require_env("INSTAGRAM_ACCESS_TOKEN")
    version = read_env_var("INSTAGRAM_GRAPH_VERSION") or "v27.0"
    base = f"{GRAPH_HOST}/{version}" if versioned else GRAPH_HOST
    url = f"{base}/{path.lstrip('/')}?{urllib.parse.urlencode(q)}"
    req = urllib.request.Request(url, headers={"User-Agent": "ConcreteComebackInbox/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=60) as resp:
            _last_call = time.monotonic()
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        _last_call = time.monotonic()
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {"error": {"message": raw[:300]}}
        raise GraphError(exc.code, payload) from None


def graph_paged(path: str, params: dict, max_items: int) -> list[dict]:
    out: list[dict] = []
    after = None
    while len(out) < max_items:
        p = dict(params)
        if after:
            p["after"] = after
        data = graph_get(path, p)
        out.extend(data.get("data", []))
        after = data.get("paging", {}).get("cursors", {}).get("after")
        if not after or not data.get("paging", {}).get("next"):
            break
    return out[:max_items]


def username_of(party: object) -> str:
    return str(party.get("username", "")).lower() if isinstance(party, dict) else ""


def conversation_has_user(conv: dict, username: str) -> bool | None:
    """True/False from the participants field; None when the API didn't return it."""
    parts = conv.get("participants")
    if not isinstance(parts, dict):
        return None
    return any(username_of(p) == username for p in parts.get("data", []))


def find_source_conversation(username: str, scan: int, state: dict) -> str:
    cached = state.get("source_conversation", {})
    if cached.get("username") == username and cached.get("id"):
        return cached["id"]
    try:
        convs = graph_paged("me/conversations", {"platform": "instagram", "fields": "participants,updated_time"}, scan)
    except GraphError as exc:
        if exc.code != 100:
            raise
        convs = graph_paged("me/conversations", {"platform": "instagram"}, scan)
    conv_id = ""
    for conv in convs:
        has = conversation_has_user(conv, username)
        if has is None:
            # participants not available: look at who sent the recent messages
            msgs = graph_get(conv["id"], {"fields": "messages{from}"}).get("messages", {}).get("data", [])
            has = any(username_of(m.get("from")) == username for m in msgs)
        if has:
            conv_id = conv["id"]
            break
    if not conv_id:
        raise SystemExit(
            f"No conversation with @{username} in the {len(convs)} most recent conversations. "
            "Send @concretecomeback a DM from that account, check the account-side message-access "
            "setting, or raise --scan."
        )
    state["source_conversation"] = {"username": username, "id": conv_id}
    return conv_id


def get_message(message_id: str) -> dict:
    last: GraphError | None = None
    for fields in MESSAGE_FIELD_SETS:
        try:
            return graph_get(message_id, {"fields": fields})
        except GraphError as exc:
            if exc.code != 100:
                raise
            last = exc
    assert last is not None
    raise last


def media_urls(message: dict) -> list[dict]:
    """Every downloadable image/video URL in a message, in order, de-duplicated."""
    found: list[dict] = []
    for att in (message.get("attachments") or {}).get("data", []):
        if not isinstance(att, dict):
            continue
        for key, kind in (("video_data", "video"), ("image_data", "image")):
            blob = att.get(key)
            if isinstance(blob, dict) and blob.get("url"):
                found.append({"url": blob["url"], "kind": kind, "source": "attachment"})
                break
        else:
            if att.get("file_url"):
                found.append({"url": att["file_url"], "kind": "file", "source": "attachment"})
    for share in (message.get("shares") or {}).get("data", []):
        if isinstance(share, dict) and share.get("url"):
            stype = str(share.get("type", "")).lower()
            kind = "video" if "reel" in stype or "video" in stype else "image"
            found.append({"url": share["url"], "kind": kind, "source": f"share:{stype or 'unknown'}"})
    seen: set[str] = set()
    unique = []
    for item in found:
        if item["url"] not in seen:
            seen.add(item["url"])
            unique.append(item)
    return unique


EXT_BY_TYPE = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/heic": ".heic", "video/mp4": ".mp4", "video/quicktime": ".mov"}


def download(url: str, dest_stem: Path) -> Path:
    """Download to a .part file and rename only when complete, so an interrupted
    download never leaves a media-N file that a later fetch mistakes for success."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, context=CTX, timeout=180) as resp:
        ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        ext = EXT_BY_TYPE.get(ctype) or mimetypes.guess_extension(ctype) or Path(urllib.parse.urlparse(url).path).suffix or ".bin"
        dest = dest_stem.with_suffix(ext)
        part = dest.with_name(dest.name + ".part")
        try:
            size = 0
            with part.open("wb") as f:
                while chunk := resp.read(1 << 20):
                    size += len(chunk)
                    if size > MAX_MEDIA_BYTES:
                        raise RuntimeError(f"media larger than {MAX_MEDIA_BYTES} bytes")
                    f.write(chunk)
            if size == 0:
                raise RuntimeError("empty download")
            expected = (resp.headers.get("Content-Length") or "").strip()
            if expected.isdigit() and int(expected) != size:
                raise RuntimeError(f"truncated download: got {size} of {expected} bytes")
            part.replace(dest)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
    return dest


def completed_download(item_dir: Path, index: int) -> Path | None:
    for path in sorted(item_dir.glob(f"media-{index}.*")):
        if path.suffix != ".part" and path.stat().st_size > 0:
            return path
    return None


# ---------------------------------------------------------------- commands


def cmd_whoami(_args: argparse.Namespace) -> int:
    me = graph_get("me", {"fields": "user_id,username,account_type"})
    print(json.dumps(me, indent=2))
    return 0


def item_dir_name(message_id: str) -> str:
    """Readable prefix plus a hash of the full ID, so distinct IDs never share a folder."""
    prefix = re.sub(r"[^A-Za-z0-9_-]", "_", message_id)[:40]
    return f"{prefix}-{hashlib.sha256(message_id.encode('utf-8')).hexdigest()[:16]}"


def needs_fetch(entry: dict | None) -> bool:
    """New messages, and staged ones whose media download failed, are (re)fetched.
    Posted, skipped and ignored items are final."""
    if entry is None:
        return True
    return entry.get("status") in ("staged", "no_media") and bool(entry.get("errors")) and not entry.get("posted")


def cmd_fetch(args: argparse.Namespace) -> int:
    username = require_env("INSTAGRAM_SOURCE_USERNAME").lstrip("@").lower()
    state = load_state()
    conv_id = find_source_conversation(username, args.scan, state)
    msgs = graph_get(conv_id, {"fields": "messages"}).get("messages", {}).get("data", [])
    # Only the 20 most recent messages in a conversation are readable.
    staged = []
    for stub in msgs[:20]:
        mid = stub.get("id")
        if not mid or not needs_fetch(state["items"].get(mid)):
            continue
        msg = get_message(mid)
        if username_of(msg.get("from")) != username:
            state["items"][mid] = {"status": "ignored", "reason": "not from source account"}
            continue
        item_dir = INBOX_DIR / item_dir_name(mid)
        item_dir.mkdir(parents=True, exist_ok=True)
        (item_dir / "message.json").write_text(json.dumps(msg, indent=2) + "\n", encoding="utf-8")
        files, errors = [], []
        for i, m in enumerate(media_urls(msg), 1):
            existing = completed_download(item_dir, i)
            if existing:  # downloaded on an earlier run; only failures are retried
                files.append(str(existing.relative_to(REPO_ROOT)))
                continue
            try:
                files.append(str(download(m["url"], item_dir / f"media-{i}").relative_to(REPO_ROOT)))
            except Exception as exc:  # keep going; the next fetch retries it
                errors.append(f"{m['source']}: {exc}")
        entry = {
            "status": "staged" if files else "no_media",
            "created_time": msg.get("created_time"),
            "text": msg.get("message", ""),
            "files": files,
            "errors": errors,
            "unsupported": bool(msg.get("is_unsupported")),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
        state["items"][mid] = entry
        staged.append({"id": mid, **entry})
    save_state(state)
    print(json.dumps({"conversation": conv_id, "new_items": staged}, indent=2))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    state = load_state()
    rows = [
        {"id": mid, **{k: v for k, v in it.items() if k in ("status", "created_time", "text", "files", "errors", "posted")}}
        for mid, it in state["items"].items()
        if args.all or it.get("status") in ("staged", "no_media")
    ]
    rows.sort(key=lambda r: str(r.get("created_time") or ""))
    print(json.dumps(rows, indent=2))
    return 0


def cmd_skip(args: argparse.Namespace) -> int:
    state = load_state()
    if args.message_id not in state["items"]:
        raise SystemExit(f"unknown item {args.message_id}")
    state["items"][args.message_id]["status"] = "skipped"
    save_state(state)
    print(f"skipped {args.message_id}")
    return 0


def load_social_module():
    path = Path(__file__).resolve().parent / "post-blog-to-social.py"
    spec = importlib.util.spec_from_file_location("post_blog_to_social", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def upload_media(social, path: Path, dry_run: bool) -> str:
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if dry_run:
        return f"dry-run-media-{path.stem}"
    payload: dict = {"filename": path.name, "content_type": ctype, "size": path.stat().st_size}
    if ctype.startswith("image/"):
        from PIL import Image

        with Image.open(path) as img:
            payload["width"], payload["height"] = img.size
    status, data = social.api("POST", "/media/upload", payload)
    if status != 201:
        raise RuntimeError(f"POST /media/upload failed: HTTP {status} {data}")
    d = data["data"]
    social.upload_binary(d["upload_url"], path, ctype, d.get("upload_method"))
    status, complete = social.api("POST", f"/media/{d['media_id']}/complete")
    if status != 200:
        raise RuntimeError(f"POST /media/{d['media_id']}/complete failed: HTTP {status} {complete}")
    return d["media_id"]


def record_posted(state: dict, item: dict, results: dict, caption: str, dry_run: bool) -> None:
    if dry_run:
        return
    item["posted"] = {"at": datetime.now(timezone.utc).isoformat(), "platforms": results, "caption": caption}
    save_state(state)


def settle(social, platform: str, rec: dict, created: dict, dry_run: bool) -> None:
    """Poll a created post and set rec["state"]: published, failed, or (still) created."""
    try:
        polled = social.poll_post_results(rec["post_id"], dry_run)
    except RuntimeError as exc:
        if "did not reach published state" in str(exc):
            rec["state"] = "created"  # still pending: never create a second post for it
            rec["note"] = "still publishing; re-run post later to reconcile"
        else:
            rec["state"] = "failed"
            rec["error"] = str(exc)[:500]
        return
    rec["state"] = "published"
    rec["platform_post_id"] = social.extract_platform_post_id(platform, created, polled)
    rec.pop("note", None)
    rec.pop("error", None)


def cmd_post(args: argparse.Namespace) -> int:
    state = load_state()
    item = state["items"].get(args.message_id)
    if not item:
        raise SystemExit(f"unknown item {args.message_id}; run `fetch` first")
    files = [REPO_ROOT / f for f in item.get("files", [])]
    if not files:
        raise SystemExit(f"{args.message_id} has no media to post")
    if item.get("errors") and not args.allow_partial:
        raise SystemExit(
            f"{args.message_id} is missing media ({'; '.join(item['errors'])}). "
            "Run `fetch` to retry the download, or pass --allow-partial to post only what arrived."
        )
    caption = Path(args.caption_file).read_text(encoding="utf-8").strip()
    if not caption:
        raise SystemExit("caption file is empty")
    platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    if "x" in platforms and len(caption) > 280:
        raise SystemExit(f"caption is {len(caption)} chars; X allows 280")

    prior = (item.get("posted") or {}).get("platforms", {}) if not args.dry_run else {}
    if all(prior.get(p, {}).get("state", "created") == "published" and p in prior for p in platforms):
        raise SystemExit(f"{args.message_id} is already published on {', '.join(platforms)}: {prior}")
    social = load_social_module()
    social.require_accounts(platforms, args.dry_run)
    results = {k: dict(v) for k, v in prior.items()}
    media_ids: list[str] | None = None
    for platform in platforms:
        rec = results.get(platform)
        if rec and rec.get("state", "created") == "created":
            # A post from an earlier run: find out what happened before creating another.
            settle(social, platform, rec, {}, args.dry_run)
            record_posted(state, item, results, caption, args.dry_run)
        if rec and rec.get("state") in ("published", "created"):
            continue
        if media_ids is None:
            media_ids = [upload_media(social, f, args.dry_run) for f in files[:10]]
        ids = media_ids[:4] if platform == "x" else media_ids
        try:
            post_id, created = social.create_platform_post(platform, caption, ids, args.dry_run)
        except RuntimeError as exc:  # nothing was created, so a retry may create it
            results[platform] = {"state": "failed", "error": str(exc)[:500]}
            record_posted(state, item, results, caption, args.dry_run)
            continue
        # Record the post the moment it exists, so a crash or failure later in this
        # run can never lead a retry to publish it twice.
        rec = results[platform] = {"post_id": post_id, "platform_post_id": "", "state": "created"}
        record_posted(state, item, results, caption, args.dry_run)
        settle(social, platform, rec, created, args.dry_run)
        record_posted(state, item, results, caption, args.dry_run)
    ok = all(results.get(p, {}).get("state") == "published" for p in platforms)
    if ok and not args.dry_run:
        # "posted" only takes the item out of the review queue; adding another
        # platform later is still allowed and is decided per platform above.
        item["status"] = "posted"
        save_state(state)
    print(json.dumps({"dry_run": args.dry_run, "message_id": args.message_id, "complete": ok, "results": results}, indent=2))
    return 0 if ok else 1


def cmd_refresh_token(_args: argparse.Namespace) -> int:
    data = graph_get("refresh_access_token", {"grant_type": "ig_refresh_token"}, versioned=False)
    token = data.get("access_token")
    if not token:
        raise SystemExit(f"refresh returned no token: { {k: v for k, v in data.items() if k != 'access_token'} }")
    write_env_var("INSTAGRAM_ACCESS_TOKEN", token)
    os.environ["INSTAGRAM_ACCESS_TOKEN"] = token
    expires = datetime.now(timezone.utc) + timedelta(seconds=int(data.get("expires_in", 0)))
    state = load_state()
    state["token"] = {"refreshed_at": datetime.now(timezone.utc).isoformat(), "expires_at": expires.isoformat()}
    save_state(state)
    print(f"token refreshed and saved to {ENV_PATH}; expires {expires:%Y-%m-%d}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("whoami").set_defaults(func=cmd_whoami)
    p = sub.add_parser("fetch")
    p.add_argument("--scan", type=int, default=50, help="recent conversations to search for the source account")
    p.set_defaults(func=cmd_fetch)
    p = sub.add_parser("list")
    p.add_argument("--all", action="store_true")
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("skip")
    p.add_argument("message_id")
    p.set_defaults(func=cmd_skip)
    p = sub.add_parser("post")
    p.add_argument("message_id")
    p.add_argument("--caption-file", required=True)
    p.add_argument("--platforms", default="instagram")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--allow-partial", action="store_true", help="post even though some attachments failed to download")
    p.set_defaults(func=cmd_post)
    sub.add_parser("refresh-token").set_defaults(func=cmd_refresh_token)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except GraphError as exc:
        print(str(exc), file=sys.stderr)
        if exc.code == 190:
            print("The access token is invalid or expired: generate a new one in the Meta App Dashboard.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
