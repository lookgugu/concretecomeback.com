#!/usr/bin/env python3
"""Unit tests for scripts/social/instagram-inbox.py (no network)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent / "instagram-inbox.py"
spec = importlib.util.spec_from_file_location("instagram_inbox", SCRIPT_PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class MediaUrlTests(unittest.TestCase):
    def test_attachments_and_shares_are_collected_in_order_without_duplicates(self) -> None:
        msg = {
            "attachments": {"data": [
                {"image_data": {"url": "https://cdn/a.jpg", "preview_url": "https://cdn/a-small.jpg"}},
                {"video_data": {"url": "https://cdn/b.mp4"}, "image_data": {"url": "https://cdn/b-thumb.jpg"}},
                {"file_url": "https://cdn/c.bin"},
            ]},
            "shares": {"data": [
                {"type": "ig_reel", "url": "https://cdn/d.mp4"},
                {"type": "ig_post", "url": "https://cdn/a.jpg"},
            ]},
        }
        self.assertEqual(
            [(m["url"], m["kind"]) for m in mod.media_urls(msg)],
            [("https://cdn/a.jpg", "image"), ("https://cdn/b.mp4", "video"), ("https://cdn/c.bin", "file"), ("https://cdn/d.mp4", "video")],
        )

    def test_text_only_message_has_no_media(self) -> None:
        self.assertEqual(mod.media_urls({"message": "hi"}), [])


class ConversationMatchTests(unittest.TestCase):
    def test_participants_match_is_case_insensitive(self) -> None:
        conv = {"participants": {"data": [{"username": "concretecomeback"}, {"username": "Some.Person"}]}}
        self.assertTrue(mod.conversation_has_user(conv, "some.person"))
        self.assertFalse(mod.conversation_has_user(conv, "someone.else"))

    def test_missing_participants_is_unknown_not_false(self) -> None:
        self.assertIsNone(mod.conversation_has_user({"id": "1"}, "x"))


class FetchRetryTests(unittest.TestCase):
    def test_only_new_or_failed_downloads_are_refetched(self) -> None:
        self.assertTrue(mod.needs_fetch(None))
        self.assertTrue(mod.needs_fetch({"status": "staged", "errors": ["image: timeout"]}))
        self.assertTrue(mod.needs_fetch({"status": "no_media", "errors": ["image: timeout"]}))
        self.assertFalse(mod.needs_fetch({"status": "staged", "errors": []}))
        self.assertFalse(mod.needs_fetch({"status": "no_media", "errors": []}))
        self.assertFalse(mod.needs_fetch({"status": "skipped", "errors": ["x"]}))
        self.assertFalse(mod.needs_fetch({"status": "ignored"}))
        self.assertFalse(mod.needs_fetch({"status": "staged", "errors": ["x"], "posted": {"platforms": {"instagram": {}}}}))


class FakeSocial:
    """PostEverywhere stand-in: per-platform create/poll outcomes are scripted."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.create_fails: set[str] = set()
        self.poll_outcome: dict[str, str] = {}  # post_id -> published | failed | pending
        self.n = 0

    def require_accounts(self, platforms, dry_run):
        return {}

    def create_platform_post(self, platform, caption, ids, dry_run):
        self.calls.append(f"create:{platform}")
        if platform in self.create_fails:
            raise RuntimeError("POST /posts failed: HTTP 500")
        self.n += 1
        return f"pe-{platform}-{self.n}", {}

    def poll_post_results(self, post_id, dry_run):
        self.calls.append(f"poll:{post_id}")
        outcome = self.poll_outcome.get(post_id, "published")
        if outcome == "failed":
            raise RuntimeError(f"Post {post_id} failed on destination: rejected")
        if outcome == "pending":
            raise RuntimeError(f"Post {post_id} did not reach published state after 8 attempts: {{}}")
        return {}

    def extract_platform_post_id(self, platform, created, polled):
        return f"native-{platform}"


class PostRetryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "m.jpg").write_bytes(b"x")
        self.caption = root / "c.txt"
        self.caption.write_text("Caption", encoding="utf-8")
        self.fake = FakeSocial()
        self.saved = (mod.REPO_ROOT, mod.STATE_FILE, mod.load_social_module, mod.upload_media)
        mod.REPO_ROOT, mod.STATE_FILE = root, root / "state.json"
        mod.load_social_module = lambda: self.fake
        mod.upload_media = lambda social, f, dry_run: "media-1"
        mod.save_state({"items": {"m1": {"status": "staged", "files": ["m.jpg"]}}})

    def tearDown(self) -> None:
        mod.REPO_ROOT, mod.STATE_FILE, mod.load_social_module, mod.upload_media = self.saved
        self.tmp.cleanup()

    def post(self, platforms: str, allow_partial: bool = False) -> int:
        args = mod.argparse.Namespace(message_id="m1", caption_file=str(self.caption), platforms=platforms, dry_run=False, allow_partial=allow_partial)
        with contextlib.redirect_stdout(io.StringIO()):
            return mod.cmd_post(args)

    def item(self) -> dict:
        return mod.load_state()["items"]["m1"]

    def test_second_platform_create_failure_keeps_first_and_retry_skips_it(self) -> None:
        self.fake.create_fails = {"x"}
        self.assertEqual(self.post("instagram,x"), 1)
        self.assertEqual(self.item()["status"], "staged")
        self.assertEqual(self.item()["posted"]["platforms"]["instagram"]["state"], "published")
        self.fake.create_fails = set()
        self.assertEqual(self.post("instagram,x"), 0)
        self.assertEqual([c for c in self.fake.calls if c.startswith("create")], ["create:instagram", "create:x", "create:x"])
        self.assertEqual(self.item()["status"], "posted")

    def test_rejected_publication_is_not_counted_as_posted_and_is_recreated(self) -> None:
        self.fake.poll_outcome = {"pe-instagram-1": "failed"}
        self.assertEqual(self.post("instagram"), 1)
        self.assertEqual(self.item()["posted"]["platforms"]["instagram"]["state"], "failed")
        self.assertEqual(self.item()["status"], "staged")
        self.assertEqual(self.post("instagram"), 0)
        self.assertEqual(self.item()["posted"]["platforms"]["instagram"]["post_id"], "pe-instagram-2")
        self.assertEqual(self.item()["status"], "posted")

    def test_still_pending_post_is_reconciled_not_duplicated(self) -> None:
        self.fake.poll_outcome = {"pe-instagram-1": "pending"}
        self.assertEqual(self.post("instagram"), 1)
        self.assertEqual(self.item()["posted"]["platforms"]["instagram"]["state"], "created")
        self.assertEqual(self.post("instagram"), 1)  # still pending: no new post
        self.fake.poll_outcome = {}
        self.assertEqual(self.post("instagram"), 0)
        self.assertEqual([c for c in self.fake.calls if c.startswith("create")], ["create:instagram"])
        self.assertEqual(self.item()["status"], "posted")

    def test_item_with_failed_downloads_is_not_posted_without_override(self) -> None:
        state = mod.load_state()
        state["items"]["m1"]["errors"] = ["attachment: timed out"]
        mod.save_state(state)
        with self.assertRaises(SystemExit):
            self.post("instagram")
        self.assertEqual(self.fake.calls, [])
        self.assertEqual(self.post("instagram", allow_partial=True), 0)

    def test_posted_item_can_go_to_another_platform_later(self) -> None:
        self.assertEqual(self.post("instagram"), 0)
        self.assertEqual(self.post("x"), 0)
        platforms = self.item()["posted"]["platforms"]
        self.assertEqual({k: v["state"] for k, v in platforms.items()}, {"instagram": "published", "x": "published"})
        with self.assertRaises(SystemExit):
            self.post("instagram,x")
        self.assertEqual([c for c in self.fake.calls if c.startswith("create")], ["create:instagram", "create:x"])

    def test_retrying_only_the_successful_platform_does_not_hide_the_failed_one(self) -> None:
        self.fake.create_fails = {"x"}
        self.assertEqual(self.post("instagram,x"), 1)
        with self.assertRaises(SystemExit):
            self.post("instagram")
        self.fake.create_fails = set()
        self.assertEqual(self.post("x"), 0)
        self.assertEqual(self.item()["posted"]["platforms"]["x"]["state"], "published")


class DownloadTests(unittest.TestCase):
    def test_short_read_against_content_length_is_rejected(self) -> None:
        class ShortResp:
            headers = {"Content-Type": "image/jpeg", "Content-Length": "1000"}

            def __init__(self) -> None:
                self.chunks = [b"1234567"]

            def read(self, n):
                return self.chunks.pop() if self.chunks else b""

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        saved = mod.urllib.request.urlopen
        mod.urllib.request.urlopen = lambda *a, **k: ShortResp()
        try:
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(RuntimeError):
                    mod.download("https://cdn/x.jpg", Path(d) / "media-1")
                self.assertEqual(list(Path(d).iterdir()), [])
        finally:
            mod.urllib.request.urlopen = saved

    def test_ids_sharing_a_long_prefix_get_distinct_folders(self) -> None:
        a, b = "a" * 100 + "1", "a" * 100 + "2"
        self.assertNotEqual(mod.item_dir_name(a), mod.item_dir_name(b))
        self.assertEqual(mod.item_dir_name(a), mod.item_dir_name(a))
        self.assertNotIn("/", mod.item_dir_name("x/../y="))

    def test_partial_or_empty_files_are_not_treated_as_downloaded(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            item_dir = Path(d)
            (item_dir / "media-1.jpg.part").write_bytes(b"half")
            (item_dir / "media-2.jpg").write_bytes(b"")
            (item_dir / "media-3.jpg").write_bytes(b"ok")
            self.assertIsNone(mod.completed_download(item_dir, 1))
            self.assertIsNone(mod.completed_download(item_dir, 2))
            self.assertEqual(mod.completed_download(item_dir, 3), item_dir / "media-3.jpg")

    def test_interrupted_download_leaves_no_file_behind(self) -> None:
        class BrokenResp:
            headers = {"Content-Type": "image/jpeg"}

            def __init__(self) -> None:
                self.sent = False

            def read(self, n):
                if not self.sent:
                    self.sent = True
                    return b"partial"
                raise TimeoutError("read timed out")

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        saved = mod.urllib.request.urlopen
        mod.urllib.request.urlopen = lambda *a, **k: BrokenResp()
        try:
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(TimeoutError):
                    mod.download("https://cdn/x.jpg", Path(d) / "media-1")
                self.assertEqual(list(Path(d).iterdir()), [])
        finally:
            mod.urllib.request.urlopen = saved


class EnvFileTests(unittest.TestCase):
    def test_replace_keeps_other_lines_and_export_prefix(self) -> None:
        text = "A=1\nexport INSTAGRAM_ACCESS_TOKEN=old\nB=2\n"
        self.assertEqual(
            mod.replace_env_line(text, "INSTAGRAM_ACCESS_TOKEN", "new"),
            "A=1\nexport INSTAGRAM_ACCESS_TOKEN=new\nB=2\n",
        )

    def test_missing_var_is_appended(self) -> None:
        self.assertEqual(mod.replace_env_line("A=1", "T", "v"), "A=1\nT=v\n")

    def test_write_env_var_is_private_and_readable_back(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            env = Path(d) / ".env"
            env.write_text("KEEP=yes\nINSTAGRAM_ACCESS_TOKEN=old\n", encoding="utf-8")
            mod.write_env_var("INSTAGRAM_ACCESS_TOKEN", "new", env)
            self.assertEqual(env.stat().st_mode & 0o777, 0o600)
            self.assertEqual(env.read_text(encoding="utf-8"), "KEEP=yes\nINSTAGRAM_ACCESS_TOKEN=new\n")
            saved = mod.os.environ.pop("INSTAGRAM_ACCESS_TOKEN", None)
            try:
                self.assertEqual(mod.read_env_var("INSTAGRAM_ACCESS_TOKEN", env), "new")
            finally:
                if saved is not None:
                    mod.os.environ["INSTAGRAM_ACCESS_TOKEN"] = saved


class GraphErrorTests(unittest.TestCase):
    def test_error_message_never_contains_request_url(self) -> None:
        err = mod.GraphError(400, {"error": {"message": "Invalid OAuth access token", "code": 190}})
        self.assertEqual(err.code, 190)
        self.assertNotIn("access_token=", str(err))


if __name__ == "__main__":
    unittest.main()
