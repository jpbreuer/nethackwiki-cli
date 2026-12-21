import unittest

from nhwiki.layout import Layout, cell_width, clip


class LayoutTests(unittest.TestCase):
	def test_labels_are_distinct_from_targets(self):
		page = Layout("bat bat bat", [(0, 3, "Bat"), (4, 7, "Bat"), (8, 11, "Club#Wood")], 7)
		self.assertEqual(page.lines, ["bat bat", "bat"])
		self.assertEqual([link.target for link in page.links], ["Bat", "Bat", "Club#Wood"])
		self.assertEqual([link.parts for link in page.links], [[(0, 0, 3)], [(0, 4, 7)], [(1, 0, 3)]])

	def test_phrase_occupies_one_navigation_stop(self):
		page = Layout("A bag of holding.", [(2, 16, "BoH")], 8)
		self.assertEqual(page.lines, ["A bag of", "holding."])
		self.assertEqual(len(page.links), 1)
		self.assertEqual(page.links[0].parts, [(0, 2, 8), (1, 0, 7)])

	def test_unicode_width_and_combining_characters(self):
		text = "雷の杖 e\u0301ye"
		self.assertEqual(cell_width(text), 10)
		self.assertEqual(clip(text, 3), "雷")
		self.assertEqual(clip(text, 8), "雷の杖 e\u0301")
		self.assertEqual(clip(text, 0), "")
		page = Layout(text, [(0, 3, "Wand"), (4, 8, "Eye")], 4)
		self.assertEqual(page.lines, ["雷の", "杖", "e\u0301ye"])
		self.assertEqual(page.links[0].parts, [(0, 0, 2), (1, 0, 1)])
		self.assertEqual(page.links[1].parts, [(2, 0, 4)])

	def test_blank_lines_and_tabs(self):
		text = "\n\n\tice\n\nbat\n"
		page = Layout(text, [(3, 6, "Ice"), (8, 11, "Bat")], 12)
		self.assertEqual(page.lines, ["", "", "        ice", "", "bat", ""])
		self.assertEqual(page.links[0].parts, [(2, 8, 11)])
		self.assertEqual(page.links[1].parts, [(4, 0, 3)])
		self.assertEqual(Layout("", [], 20).lines, [""])

	def test_map_spaces_survive_and_long_word_wraps(self):
		row = "    | .   .@.* |"
		self.assertEqual(Layout(row, [], 20).lines, [row])
		self.assertEqual("".join(Layout(row, [], 6).lines), row)
		page = Layout("abcdefghij", [(0, 10, "Long")], 4)
		self.assertEqual(page.lines, ["abcd", "efgh", "ij"])
		self.assertEqual(page.links[0].parts, [(0, 0, 4), (1, 0, 4), (2, 0, 2)])
