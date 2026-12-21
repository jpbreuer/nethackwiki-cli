"""Exercise keyboard navigation without opening a terminal or loading curses."""

import unittest

from nhwiki import store
from nhwiki.reader import Reader
from tests import test_cli


class ReaderTests(unittest.TestCase):
	def setUp(self):
		test_cli.CliTests.setUp(self)
		db = store.connect(self.path)
		self.addCleanup(db.close)
		self.reader = Reader(db, 10)
		self.reader.resize(80, 20)

	def selected_label(self):
		r = self.reader
		parts = r.selected.parts
		for row, _, _ in parts:
			self.assertTrue(r.view.top <= row < r.view.top + r.height)
		return "".join(r.layout.lines[row][start:end] for row, start, end in parts)

	def test_follow_label_and_return_to_exact_selection(self):
		r = self.reader
		r.resize(40, 4)
		r.execute("FW")
		self.assertEqual(self.selected_label(), "wand")
		r.step(1)
		self.assertEqual(self.selected_label(), "bats")
		self.assertEqual(r.selected.target, "frost bat")
		position = r.view.top
		self.assertGreater(position, 0)
		r.follow()
		self.assertEqual(r.view.title, "Frost bat")
		self.assertIsNone(r.selected)
		r.execute("back")
		self.assertEqual(r.view.title, "Fake wand")
		self.assertEqual(r.view.top, position)
		self.assertEqual(self.selected_label(), "bats")
		r.step(-1)
		self.assertEqual(self.selected_label(), "wand")

	def test_missing_target_leaves_selection_and_history_unchanged(self):
		r = self.reader
		r.execute("Pray")
		r.execute("FW")
		with self.assertRaisesRegex(ValueError, "wand"):
			r.follow()
		self.assertEqual(r.view.title, "Fake wand")
		self.assertEqual(self.selected_label(), "wand")
		r.execute("back")
		self.assertEqual(r.view.title, "Pray")

	def test_section_limits_links_and_repositions_labels(self):
		r = self.reader
		r.execute("Rare")
		self.assertEqual([link.target for link in r.layout.links], ["frost bat"])
		self.assertEqual(self.selected_label(), "bats")
		r.follow()
		self.assertEqual(r.view.title, "Frost bat")
		r.execute("back")
		self.assertEqual(self.selected_label(), "bats")
		r.execute("section History")
		self.assertIsNone(r.selected)
		self.assertFalse(r.layout.links)

	def test_results_move_by_title_and_skip_snippets(self):
		r = self.reader
		r.execute("search wand")
		self.assertEqual(r.selected.target, "Fake wand")
		r.step(1)
		self.assertEqual(r.selected.target, "Frost bat")
		r.follow()
		self.assertEqual(r.view.title, "Frost bat")
		r.execute("back")
		self.assertEqual(r.selected.target, "Frost bat")
		r.step(-1)
		r.follow()
		self.assertEqual(r.view.title, "Fake wand")

	def test_menu_selection_returns_to_article(self):
		r = self.reader
		r.execute("FW")
		r.execute("links")
		r.step(1)
		r.follow()
		self.assertEqual(r.view.title, "Frost bat")
		r.execute("back")
		self.assertEqual(r.view.kind, "article")
		self.assertEqual(self.selected_label(), "wand")
		r.execute("sections")
		r.step(1)
		self.assertEqual(r.selected.target, "rare_cases")
		r.follow()
		self.assertEqual(self.selected_label(), "bats")

	def test_resize_rewraps_text_and_keeps_selection_visible(self):
		r = self.reader
		r.execute("FW")
		r.step(1)
		rows = len(r.layout.lines)
		r.resize(15, 4)
		self.assertGreater(len(r.layout.lines), rows)
		self.assertEqual(self.selected_label(), "bats")
		r.resize(80, 20)
		self.assertEqual(r.view.top, 0)
		self.assertEqual(self.selected_label(), "bats")

	def test_paging_on_screens_without_links_and_at_boundaries(self):
		r = self.reader
		r.resize(40, 4)
		r.execute("FW")
		r.turn(-1)
		self.assertEqual(r.view.top, 0)
		r.turn(1)
		self.assertEqual(r.view.top, r.height)
		self.assertIsNone(r.selected)
		r.follow()  # Enter advances when there is no visible link.
		self.assertEqual(r.view.top, 2 * r.height)
		self.assertEqual(self.selected_label(), "bats")
		r.turn(1)
		self.assertEqual(r.view.top, r.last_top)
		r.turn(1)
		self.assertEqual(r.view.top, r.last_top)
		r.scroll(0)
		self.assertEqual(self.selected_label(), "wand")
