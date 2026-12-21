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
