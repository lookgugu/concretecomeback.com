#!/usr/bin/env python3
"""Unit tests for scripts/social/instagram-inbox.py (no network)."""

from __future__ import annotations

import importlib.util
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
