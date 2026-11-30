#!/usr/bin/env python3
"""Unit tests for scripts/social/post-blog-to-social.py."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent / "post-blog-to-social.py"
spec = importlib.util.spec_from_file_location("post_blog_to_social", SCRIPT_PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class PostBlogToSocialTests(unittest.TestCase):
    def test_markdown_table_is_never_treated_as_raw_pipe_paragraph(self) -> None:
        meta = {
            "slug": "test-table-post",
            "title": "Test Table Post",
            "author": "Marcus Webb",
            "description": "Short summary.",
            "body": (
                "Opening direct answer paragraph for older skaters.\n\n"
                "## Section With Prose and Table\n\n"
                "First prose paragraph explaining the mechanical setup.\n\n"
                "| Wheel Diameter | Pad Thickness | Bolts |\n"
                "|---|---|---|\n"
                "| 54mm | 1/8 inch | 1 inch |\n"
                "| 58mm | 1/4 inch | 1 1/4 inch |\n\n"
                "Second prose paragraph after the table.\n\n"
                "## Section With Only Table\n\n"
                "| Solvent | Water Content | Verdict |\n"
                "|---|---|---|\n"
                "| 99% IPA | 1% | Best winter flush |\n"
                "| 70% IPA | 30% | Avoid flash rust |\n"
            ),
        }
        parsed = mod.extract_structured_content(meta)
        self.assertEqual(len(parsed["sections"]), 2)

        sec1 = parsed["sections"][0]
        self.assertEqual(len(sec1["paragraphs"]), 2)
        for p in sec1["paragraphs"]:
            self.assertNotIn("|", p)

        sec2 = parsed["sections"][1]
        self.assertEqual(len(sec2["paragraphs"]), 0)
        self.assertEqual(len(sec2["subpoints"]), 2)
        self.assertEqual(sec2["subpoints"][0]["title"], "99% IPA")
        self.assertIn("Water Content: 1%", sec2["subpoints"][0]["body"])
        self.assertNotIn("|", sec2["subpoints"][0]["body"])

        caption = mod.build_instagram_caption(meta, parsed, ["@35thnorth"])
        self.assertNotIn("|", caption)
        self.assertIn("@35thnorth", caption)

        thread = mod.build_x_thread(meta, parsed)
        for tweet in thread:
            self.assertNotIn("|", tweet)

    def test_table_after_h3_does_not_pollute_subpoint_body(self) -> None:
        meta = {
            "slug": "test-h3-table",
            "title": "Test H3 Table",
            "author": "Jo Fairweather",
            "body": (
                "Intro paragraph.\n\n"
                "## Main Section\n\n"
                "### 1. First Subpoint\n\n"
                "Subpoint explanation sentence.\n\n"
                "| Col A | Col B |\n"
                "|---|---|\n"
                "| A1 | B1 |\n\n"
                "Trailing section paragraph after table.\n"
            ),
        }
        parsed = mod.extract_structured_content(meta)
        sec = parsed["sections"][0]
        self.assertEqual(len(sec["subpoints"]), 1)
        self.assertEqual(sec["subpoints"][0]["body"], "Subpoint explanation sentence.")
        self.assertEqual(sec["paragraphs"], ["Trailing section paragraph after table."])

    def test_h3_table_caption_is_not_an_empty_takeaway(self) -> None:
        # "### Table 1: ..." directly above a table is the table's caption, not a key
        # point. Treating it as one published a title-only bullet ("Table 1: ...:")
        # and an empty carousel slide, and dropped the table rows.
        meta = {
            "slug": "test-table-caption",
            "title": "Test Table Caption",
            "author": "Jo Fairweather",
            "description": "Short summary.",
            "body": (
                "Intro paragraph.\n\n"
                "## Section With Prose and Captioned Table\n\n"
                "Evidence paragraph for the section.\n\n"
                "### Table 1: Treatment Paths\n\n"
                "| Path | Window |\n"
                "|---|---|\n"
                "| Rehab | 6 to 12 weeks |\n\n"
                "## Section With Only Captioned Table\n\n"
                "### Table 2: Clearance Checklist\n\n"
                "| Benchmark | Target |\n"
                "|---|---|\n"
                "| Effusion | Zero trace |\n"
            ),
        }
        parsed = mod.extract_structured_content(meta)
        sec1, sec2 = parsed["sections"]

        self.assertEqual(sec1["subpoints"], [])
        self.assertEqual(sec1["paragraphs"], ["Evidence paragraph for the section."])

        self.assertEqual(len(sec2["subpoints"]), 1)
        self.assertEqual(sec2["subpoints"][0]["title"], "Effusion")
        self.assertIn("Target: Zero trace", sec2["subpoints"][0]["body"])

        caption = mod.build_instagram_caption(meta, parsed, [])
        self.assertNotIn("Table 1", caption)
        self.assertNotIn("Table 2", caption)
        for tweet in mod.build_x_thread(meta, parsed):
            self.assertNotIn("Table 1", tweet)
            self.assertNotIn("Table 2", tweet)

    def test_heading_without_body_never_becomes_a_takeaway(self) -> None:
        meta = {
            "slug": "test-empty-h3",
            "title": "Test Empty H3",
            "author": "Sam Torres",
            "body": (
                "Intro paragraph.\n\n"
                "## Main Section\n\n"
                "### Heading Followed By A List\n\n"
                "- First item.\n"
                "- Second item.\n"
            ),
        }
        sec = mod.extract_structured_content(meta)["sections"][0]
        self.assertEqual([sp["body"] for sp in sec["subpoints"]], ["First item.", "Second item."])

    def test_strip_md_keeps_comparison_signs_but_drops_blockquote_markers(self) -> None:
        self.assertEqual(mod.strip_md("Deep Flexion Hazard (>90 Degrees)"), "Deep Flexion Hazard (>90 Degrees)")
        self.assertEqual(mod.strip_md("> Quoted line\n> second line"), "Quoted line second line")

    def test_real_new_blog_posts_produce_pipe_free_captions_and_threads(self) -> None:
        slugs = [
            "skateboard-riser-pads-vs-shock-pads-older-skaters",
            "skateboard-deck-concave-mellow-vs-steep-older-skaters",
            "cleaning-skateboard-bearings-damp-winter-sessions",
            "choosing-a-local-skate-shop-older-returning-skater",
            "skateboarding-after-meniscus-tear-knee-surgery",
        ]
        for slug in slugs:
            path = mod.BLOG_DIR / f"{slug}.md"
            meta = mod.parse_markdown_post(path)
            parsed = mod.extract_structured_content(meta)
            handles = mod.extract_directory_handles(meta["body"])
            caption = mod.build_instagram_caption(meta, parsed, handles)
            thread = mod.build_x_thread(meta, parsed)

            self.assertNotIn("|", caption, f"Raw pipe found in Instagram caption for {slug}")
            for tweet in thread:
                self.assertNotIn("|", tweet, f"Raw pipe found in X thread for {slug}")
                self.assertLessEqual(len(tweet), 275, f"Tweet exceeds 275 chars ({len(tweet)}) for {slug}: {tweet}")
            for sec in parsed["sections"]:
                for p in sec["paragraphs"]:
                    self.assertNotIn("|", p, f"Raw pipe found in paragraph of {slug}")
                for sp in sec["subpoints"]:
                    self.assertNotIn("|", sp["title"], f"Raw pipe found in subpoint title of {slug}")
                    self.assertNotIn("|", sp["body"], f"Raw pipe found in subpoint body of {slug}")
                    self.assertTrue(sp["body"].strip(), f"Empty takeaway {sp['title']!r} in {slug}")


if __name__ == "__main__":
    unittest.main()
