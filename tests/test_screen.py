"""Drive terminal key handling with no live terminal or network."""

import unittest
from unittest.mock import Mock, patch

from nhwiki import store
from tests import test_cli

try:
	import curses
	from nhwiki import screen
except ImportError:
	curses = None


@unittest.skipUnless(curses, "Python was built without curses")
class ScreenTests(unittest.TestCase):
	def setUp(self):
		test_cli.CliTests.setUp(self)
		self.db = store.connect(self.path)
		self.addCleanup(self.db.close)
		self.window = Mock()
		self.window.getmaxyx.return_value = (24, 80)
		with patch.object(curses, "has_colors", return_value=False):
			self.ui = screen.Terminal(self.window, self.db, 10)
		self.reader = self.ui.reader

	def type_command(self, text):
		for char in text:
			self.assertTrue(self.ui.key(char))
		return self.ui.key("\r")

	def test_keys_select_follow_and_restore_highlight(self):
		self.type_command("FW")
		self.ui.key(curses.KEY_DOWN)
		self.ui.draw()
		writes = [call.args for call in self.window.addstr.call_args_list]
		self.assertTrue(any(s == "bats" and attr & curses.A_REVERSE for y, x, s, attr in writes))
		self.assertTrue(any(s == "wand" and attr & curses.A_UNDERLINE for y, x, s, attr in writes))
		self.assertTrue(any("frost bat" in s for y, x, s, attr in writes))
		self.ui.key("\r")
		self.assertEqual(self.reader.view.title, "Frost bat")
		self.ui.key(curses.KEY_LEFT)
		self.assertEqual(self.reader.selected.target, "frost bat")
		self.ui.key(curses.KEY_UP)
		self.assertEqual(self.reader.selected.target, "wand")
		self.ui.key("\t")
		self.ui.key(curses.KEY_RIGHT)
		self.assertEqual(self.reader.view.title, "Frost bat")
		self.assertFalse(self.type_command("q"))

	def test_editing_does_not_move_between_pages(self):
		self.type_command("Dot")
		self.type_command("FW")
		self.ui.key("a")
		self.ui.key(curses.KEY_LEFT)
		self.ui.key("b")
		self.assertEqual(self.ui.command, "ba")
		self.ui.key("\x1b")
		self.assertEqual(self.ui.command, "")
		self.assertEqual(self.reader.view.title, "Fake wand")
		self.ui.key(curses.KEY_BACKSPACE)
		self.assertEqual(self.reader.view.title, "Dot")
		self.assertFalse(self.ui.key("\x04"))

	def test_standard_and_application_arrow_sequences(self):
		for prefix in ("[", "O"):
			for last, expected in zip("ABCD", (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_RIGHT, curses.KEY_LEFT)):
				self.window.get_wch.side_effect = ["\x1b", prefix, last]
				self.assertEqual(screen.get_key(self.window), expected)
				self.window.timeout.assert_called_with(-1)

	def test_find_keys_are_immediate_and_preserve_a_link_target(self):
		self.type_command("FW")
		self.type_command("/.")
		self.ui.key("N")
		self.assertEqual(self.reader.finding.index, 4)
		self.ui.key("n")
		self.assertEqual(self.reader.finding.index, 0)
		self.assertEqual(self.ui.command, "")
		self.ui.draw()
		writes = [call.args for call in self.window.addstr.call_args_list]
		self.assertTrue(any("Match 1 of 5" in text for _, _, text, _ in writes))
		self.assertTrue(any(text == "." and style & curses.A_REVERSE for _, _, text, style in writes))
		self.type_command("/bats")
		self.ui.key("\r")
		self.assertEqual(self.reader.view.title, "Frost bat")
		self.ui.key(curses.KEY_LEFT)
		self.assertEqual(self.reader.finding.query, "bats")
		self.ui.key("\x1b")
		self.assertIsNone(self.reader.finding)
		self.assertEqual(self.reader.selected.target, "frost bat")

	def test_help_from_each_view_and_while_editing(self):
		for command in ("", "search wand", "FW", "/bats", "sections", "links"):
			if command:
				self.type_command(command)
			current = self.reader.view
			self.ui.key("?")
			self.assertTrue(self.reader.help_open)
			self.ui.key("2")
			self.assertEqual(self.ui.topic, 1)
			self.ui.key(curses.KEY_RIGHT)
			self.assertEqual(self.ui.topic, 2)
			self.ui.key(curses.KEY_LEFT)
			self.ui.key(curses.KEY_DOWN)
			self.assertEqual(self.ui.help_top, 1)
			self.ui.key("\x1b")
			self.assertFalse(self.reader.help_open)
			self.assertIs(self.reader.view, current)
		self.ui.key(curses.KEY_LEFT)
		for char in "/test":
			self.ui.key(char)
		self.ui.key(curses.KEY_LEFT)
		self.ui.key(curses.KEY_F1)
		self.assertTrue(self.reader.help_open)
		self.ui.key(curses.KEY_F1)
		self.assertEqual((self.ui.command, self.ui.cursor), ("/test", 4))
		self.assertEqual(self.reader.finding.query, "bats")

	def test_help_shortcut_visible_on_narrow_screens(self):
		self.window.getmaxyx.return_value = (12, 32)
		for command in ("", "FW", "/bats", "links"):
			if command:
				self.type_command(command)
			self.window.reset_mock()
			self.ui.draw()
			hints = [c.args[2] for c in self.window.addstr.call_args_list if c.args[0] == 10]
			self.assertIn("? help", hints[0])
		self.ui.key("x")
		self.ui.draw()
		self.assertTrue(any("F1 help" in c.args[2] for c in self.window.addstr.call_args_list))

	def test_legacy_symbol_fallback(self):
		import sqlite3
		from contextlib import closing

		with closing(sqlite3.connect(self.path)) as db:
			db.execute("DROP TABLE symbols")
			db.commit()
		self.assertEqual(store.symbols(self.db), {})
		reader = screen.Reader(self.db, 10)
		reader.execute("FW")
		self.assertEqual(reader.selected.target, "wand")
