"""Find text in the open article without leaving the offline reader."""

import io
import unittest
from contextlib import redirect_stdout

from nhwiki import store
from nhwiki.find import Find
from nhwiki.interactive import Browser
from nhwiki.layout import Layout
from nhwiki.reader import Reader
from tests import test_cli


class MatchTests(unittest.TestCase):
	def test_start_at_reading_position_or_wrap_to_first(self):
		text = "Ice, ice and ICE."
		for start, expected in ((0, 0), (1, 1), (5, 1), (8, 2), (len(text), 0)):
			with self.subTest(start=start):
				self.assertEqual(Find.start(text, "ice", start).index, expected)
		with self.assertRaises(ValueError):
			Find.start(text, "   ", 0)

	def test_phrase_highlight_uses_display_columns_after_tab_expansion(self):
		layout = Layout("\tIce crystal", [], 11)
		find = Find.start(layout.text, "ice crystal", 0)
		parts = layout.parts(*find.current)
		self.assertEqual(parts, [(0, 8, 11), (1, 0, 8)])
		# A screen starting halfway through this phrase still has a match.
		self.assertEqual(len(list(find.visible(*layout.ranges[1]))), 1)


class FindTests(unittest.TestCase):
	def setUp(self):
		test_cli.CliTests.setUp(self)
		self.db = store.connect(self.path)
		self.addCleanup(self.db.close)
		self.reader = Reader(self.db, 10)
		self.reader.resize(40, 3)

	def visible(self):
		r = self.reader
		return "\n".join(r.layout.lines[r.view.top:r.view.top + r.height])

	def test_literal_period_next_previous_and_wrap(self):
		r = self.reader
		r.execute("FW")
		r.execute("/.")
		self.assertEqual(len(r.view.find.matches), 5)
		self.assertEqual(r.view.find.index, 0)
		self.assertIn("testing.", self.visible())
		for key, index, phrase in (
			("N", 4, "Old."),
			("N", 3, "Zap bats."),
			("n", 4, "Old."),
			("n", 0, "testing."),
			("n", 1, "Another paragraph."),
		):
			r.execute(key)
			self.assertEqual(r.view.find.index, index)
			self.assertIn(phrase, self.visible())

	def test_case_insensitive_phrase_wraps_and_survives_resize(self):
		r = self.reader
		r.resize(18, 3)
		r.execute("FW")
		r.execute("find USED for Testing.")
		self.assertEqual(len(r.view.find.matches), 1)
		self.assertIn("used for\ntesting.", self.visible())
		r.resize(60, 2)
		self.assertIn("used for testing.", self.visible())
		r.execute("N")
		self.assertEqual(r.view.find.index, 0)
		r.execute("clear")
		self.assertIsNone(r.view.find)
		self.assertEqual(r.view.title, "Fake wand")

	def test_each_occurrence_on_one_line_has_its_own_stop(self):
		r = self.reader
		r.execute("Frost bat")
		r.execute("/a")
		self.assertEqual(len(r.view.find.matches), 4)
		for index in (1, 2, 3, 0):
			r.execute("n")
			self.assertEqual(r.view.find.index, index)
			self.assertEqual(r.view.top, 0)

	def test_section_limits_find_to_rendered_text_and_link_labels(self):
		r = self.reader
		r.execute("Rare")
		r.execute("/bats")
		self.assertIn("Zap bats.", self.visible())
		self.assertEqual(r.selected.target, "frost bat")
		for term in ("frost bat", "Hold it.", "testing"):
			with self.subTest(term=term), self.assertRaises(ValueError):
				r.execute("/" + term)

	def test_find_while_a_menu_is_open_preserves_article_and_choices(self):
		for browser in (self.reader, Browser(self.db, 10)):
			with self.subTest(mode=type(browser).__name__), redirect_stdout(io.StringIO()):
				browser.execute("FW")
				browser.execute("/wand")
				browser.execute("links")
				with self.assertRaises(ValueError):
					browser.execute("find bats")
				self.assertEqual(browser.current.find.query, "wand")
				browser.execute("2")
				self.assertEqual(browser.current.title, "Frost bat")

	def test_no_matches_do_not_move_or_replace_history(self):
		r = self.reader
		r.execute("Dot")
		r.execute("FW")
		r.execute("/Old.")
		position = r.view.top, r.view.focus
		with self.assertRaises(ValueError):
			r.execute("/[missing")
		self.assertEqual((r.view.top, r.view.focus), position)
		self.assertIn("Old.", self.visible())
		r.execute("back")
		self.assertEqual(r.view.title, "Dot")

	def test_matches_are_per_view_and_return_with_history(self):
		r = self.reader
		r.execute("FW")
		r.execute("/.")
		r.execute("N")
		r.execute("Frost bat")
		self.assertIsNone(r.view.find)
		r.execute("/violet")
		r.execute("back")
		self.assertEqual(r.view.find.query, ".")
		self.assertEqual(r.view.find.index, 4)
		self.assertIn("Old.", self.visible())
		r.execute("forward")
		self.assertEqual(r.view.find.query, "violet")

	def test_global_search_from_home_and_article(self):
		r = self.reader
		r.execute("/violet")
		self.assertEqual(r.view.kind, "results")
		r.follow()
		r.execute("/bat")
		self.assertEqual(r.view.kind, "article")
		r.execute("search testing")
		self.assertEqual(r.view.kind, "results")
		self.assertEqual(r.selected.target, "Fake wand")
		r.execute("back")
		self.assertEqual(r.view.find.query, "bat")

	def test_plain_prompt_moves_between_pages_and_clears(self):
		browser = Browser(self.db, 10)
		browser.height = 3
		with redirect_stdout(io.StringIO()):
			browser.execute("FW")
			browser.execute("/.")
			first = browser.current.page
			browser.execute("N")
			self.assertGreater(browser.current.page, first)
			self.assertEqual(browser.current.find.index, 4)
			browser.execute("n")
			self.assertEqual(browser.current.page, first)
			browser.execute("clear")
			self.assertIsNone(browser.current.find)
