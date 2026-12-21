"""Run complete offline sessions against the same miniature wiki as the CLI tests."""

import io
import re
import sqlite3
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from unittest.mock import patch

from nhwiki import cli, store
from tests import test_cli


class InteractiveTests(unittest.TestCase):
	setUp = test_cli.CliTests.setUp

	def session(self, *commands, args=("-i",)):
		script = io.StringIO("".join(line + "\n" for line in commands))
		output = io.StringIO()
		with patch("sys.stdin", script), redirect_stdout(output), redirect_stderr(output):
			status = cli.main(list(args))
		self.assertEqual(status, 0, output.getvalue())
		return output.getvalue()

	def assert_order(self, output, *parts):
		remaining = output.casefold()
		for part in parts:
			_, found, remaining = remaining.partition(part.casefold())
			self.assertTrue(found, f"Expected {part!r} in sequence\n{output}")

	def test_search_select_back_and_reopen_results(self):
		out = self.session("search violet wand", "1", "back", "1", "q")
		# The article title appears once on each result list and once per visit.
		self.assert_order(out, "Frost bat", "Frost bat", "violet bat", "Frost bat", "Frost bat", "violet bat")

	def test_title_search_offers_multiple_numbered_choices(self):
		out = self.session("titles a", "2", "b", "1", "quit", args=("interactive",))
		self.assert_order(out, "Pray", "Fake wand", "Base price 12", "Pray", "Fake wand", "Ask.")

	def test_follow_filtered_link_and_return_to_parent_article(self):
		out = self.session("links frost", "1", "back", "quit", args=("--interactive", "FW"))
		self.assert_order(out, "Base price 12", "frost bat", "violet bat", "Base price 12")

	def test_return_to_redirected_section(self):
		out = self.session("open Rare", "links frost", "1", "b", "q")
		self.assert_order(out, "Zap", "violet bat", "Zap")
		self.assertNotIn("Hold it.", out)

	def test_page_position_survives_link_back_and_forward(self):
		# Give each screen unique content without assuming a particular page length.
		lines = "".join(f"Entry {n}\n" for n in range(200))
		with closing(sqlite3.connect(self.path)) as db:
			db.execute("UPDATE articles SET body = ? || body WHERE title = 'Fake wand'", (lines,))
			db.commit()
		out = self.session("FW", "next", "next", "prev", "links frost", "1", "back", "forward", "q")
		screens = re.findall(r"(?:Entry \d+\n)+", out)
		self.assertEqual(len(screens), 5, out)
		first, second, third, previous, restored = screens
		self.assertEqual(len({first, second, third}), 3)
		self.assertEqual(previous, second)
		self.assertEqual(restored, second)
		self.assert_order(out, previous, "violet bat", restored, "violet bat")

	def test_new_navigation_discards_forward_history(self):
		out = self.session("Pray", "Dot", "back", "FW", "forward", "q")
		self.assert_order(out, "Ask.", "Another symbol.", "Ask.", "Base price 12")
		self.assertEqual(out.count("Another symbol."), 1)

	def test_multiple_back_steps_skip_failed_navigation(self):
		out = self.session("Fake wand", "open Frost bat", "open Dot", "open Missing", "b", "back", "q")
		self.assert_order(out, "Base price 12", "violet bat", "Another symbol.", "violet bat", "Base price 12")

	def test_bad_selections_and_empty_search_preserve_choices(self):
		out = self.session("titles a", "0", "999", "search nosuchword", "1", "q")
		self.assertIn("Ask.", out)
		self.assertNotIn("Base price 12", out)

	def test_section_menu_and_named_section(self):
		out = self.session("sections", "2", "back", "section History", "q", args=("-i", "Fake", "wand"))
		self.assert_order(out, "Hold it.", "rare_cases", "History", "Zap", "Hold it.", "Old.", "Old.")

	def test_help_eof_and_quit(self):
		out = self.session("back", "help", "open #pray")
		for word in ("search", "links", "back", "Ask."):
			self.assertIn(word, out)
		self.assertNotIn("Ask.", self.session("quit", "open Pray"))

	def test_open_number_looks_up_title_instead_of_following_link(self):
		with closing(sqlite3.connect(self.path)) as db:
			store.insert(db, "1", "", "Pray", "3", "2025-01-01")
			db.commit()
		out = self.session("search violet", "open 1", "back", "1", "q")
		self.assert_order(out, "Frost bat", "Ask.", "Frost bat", "violet bat")

	def test_interactive_json_rejected(self):
		with self.assertRaises(SystemExit) as error:
			self.session(args=("-i", "--json"))
		self.assertEqual(error.exception.code, 2)
