"""End-to-end command tests on a small, invented wiki."""

import io
import json
import os
import sqlite3
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from nhwiki import cli, store


class CliTests(unittest.TestCase):
	def setUp(self):
		temp = TemporaryDirectory()
		self.addCleanup(temp.cleanup)
		self.path = Path(temp.name) / "test wiki ?.db"
		env = patch.dict(os.environ, {"NHWIKI_DB": str(self.path)})
		env.start()
		self.addCleanup(env.stop)
		guard = patch("socket.socket.connect", side_effect=AssertionError("Unexpected network access"))
		guard.start()
		self.addCleanup(guard.stop)
		db = sqlite3.connect(self.path)
		pages = {
			"Fake wand": "{{wand|cost=12}}\nA [[wand]] used for testing.\n\nAnother paragraph.\n"
				"==Uses==\nHold it.\n===rare_cases===\nZap [[frost bat|bats]].\n==History==\nOld.",
			"Frost bat": "A violet bat with a wand.",
			"Hash mark": "A symbol.",
			"Dot": "Another symbol.",
			"Pray": "Ask.",
			"Source:demo.c": 'Listing\n <span id="line1">1. if (a &lt; b) {</span>\n'
				' <span id="line2">2.     return 4;</span>',
		}
		aliases = {"FW": "Fake_wand", "Rare": "FW#rare_cases", "Gone": "FW#Old",
			"Circular": "Loop", "Loop": "Circular", "Missing": "No such thing", "demo.c": "Source:demo.c"}
		store.create(db)
		for title, text in pages.items():
			ns = 100 if title.startswith("Source:") else 0
			store.insert(db, title, text, "", "2", "2026-01-01", ns)
		for alias, target in aliases.items():
			store.insert(db, alias, "", target, "1", "2025-01-01")
		store.finish(db, {"source": "fixture", "imported": "today", "latest": "yesterday"}, {}, lambda _: None)
		db.commit()
		db.close()

	def command(self, *args, code=0):
		out, err = io.StringIO(), io.StringIO()
		with redirect_stdout(out), redirect_stderr(err):
			actual = cli.main(list(args))
		self.assertEqual(actual, code, err.getvalue())
		self.error = err.getvalue()
		return out.getvalue()

	def test_article(self):
		out = self.command("fake", "WAND", "--brief")
		self.assertIn("Base price 12 zm", out)
		self.assertIn("used for testing", out)
		self.assertNotIn("Another paragraph", out)
		self.assertIn("wiki/Fake_wand", out)
		self.assertIn("{{wand", self.command("--raw", "FW"))
		self.assertEqual(self.command("--links", "fw").splitlines(), ["wand", "frost bat"])

	def test_title_symbols_and_extended_commands(self):
		self.assertIn("Hash mark", self.command("#"))
		self.assertIn("Dot", self.command("."))
		self.assertIn("Pray", self.command("#pray"))

	def test_section_includes_children(self):
		data = json.loads(self.command("--json", "FW", "--section", "uses"))
		self.assertEqual(data["title"], "Fake wand")
		self.assertIn("Zap bats.", data["text"])
		self.assertNotIn("History", data["text"])
		self.assertIn("rare_cases", self.command("FW", "--sections"))
		for args in [("rare",), ("FW#rare_cases",), ("FW", "-s", "rare cases")]:
			text = self.command(*args)
			self.assertIn("Zap bats.", text)
			self.assertNotIn("Hold it.", text)

	def test_invalid_target_and_stale_section(self):
		for name, message in [("Circular", "loop"), ("Missing", "missing"), ("Fake wand#bad", "No section")]:
			self.command(name, code=1)
			self.assertIn(message, self.error)
		self.assertIn("History", self.command("Gone"))
		self.assertIn("Showing all", self.error)

	def test_info_and_no_database(self):
		info = json.loads(self.command("info", "--json"))
		self.assertEqual((info["articles"], info["sources"], info["redirects"]), (5, 1, 7))
		self.assertEqual(info["bytes"], self.path.stat().st_size)
		absent = self.path.with_name("absent.db")
		self.command("--db", str(absent), "info", code=1)
		self.assertIn("nhwiki update", self.error)
		self.assertFalse(absent.exists())

	def test_search_and_suggestions(self):
		data = json.loads(self.command("search", "--json", "wanD", "violet", "-n", "1"))
		self.assertEqual([item["title"] for item in data], ["Frost bat"])
		self.assertIn("FW → Fake_wand", self.command("titles", "fw"))
		self.assertEqual(self.command("search", "wand", "NOT", '"broken', "--json", code=1).strip(), "[]")
		self.command("frostt bat", code=1)
		self.assertIn("Frost bat", self.error)

	def test_source_code_direct_lookup_only(self):
		self.assertIn("a < b", self.command("demo.c"))
		self.assertIn("return 4", self.command("demo.c#line2"))
		self.assertNotIn("a < b", self.command("demo.c#line2"))
		self.command("search", "return", code=1)
