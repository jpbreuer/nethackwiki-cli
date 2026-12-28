import unittest
from unittest.mock import patch

try:
	import pyte
except ImportError:
	pyte = None
else:
	from nhwiki import adaptive as ui


@unittest.skipUnless(pyte, "needs the layout extra")
class LayoutTests(unittest.TestCase):
	def setUp(self):
		self.rows = ["│" + " " * 80 + "││" + " " * 120 + "│"] * 75
		for y in (0, 47, 48, 70, 71, 74):
			self.put(y, 0, "┌" + "─"*80 + "┐" if y in (0,48,71) else "└" + "─"*80 + "┘")
		self.put(72, 1, "Hero St:18")
		self.put(73, 1, "Dlvl:3 HP:29(29) T:707")

	def put(self, y, x, text):
		row = self.rows[y]
		self.rows[y] = row[:x] + text + row[x+len(text):]

	def test_border_damage(self):
		for y in (0, 47, 48, 70, 71, 74):
			self.put(y, 7, " ")
		self.put(55, 81, " ")
		self.put(30, 95, "┘")
		self.assertTrue(ui.game_grid(self.rows))
		self.assertTrue(ui.game_grid([r.translate(str.maketrans(ui.PLAIN)) for r in self.rows]))
		self.assertFalse(ui.game_grid([" "*204]*75))

	def test_menu_and_recovery(self):
		screen = pyte.Screen(204,75)
		pane = ui.Pane(screen, None)
		def draw():
			for y, row in enumerate(self.rows):
				for x, char in enumerate(row):
					screen.buffer[y][x] = ui.BLANK._replace(data=char)
			with patch.object(ui, "maptext", None), patch.object(ui, "output"):
				pane.draw(143,61)
			return "\n".join(pane.prev)
		self.put(74, 10, " ")
		self.assertIn("Dungeon", draw())
		for y, x in ((0,33), (17,90), (50,42)):
			before = self.rows.copy()
			self.put(y,x,"┌" + "─"*18 + "┐")
			self.put(y+1,x,"│Inventory in use  │")
			self.put(y+2,x,"└" + "─"*18 + "┘")
			self.assertIn("Inventory in use", draw())
			self.assertFalse(pane.in_game)
			pane.offset = 15
			self.rows = before
			self.put(10, 4, "┌")
			result = draw()
			self.assertTrue(pane.in_game)
			self.assertEqual(pane.offset,0)
			self.assertIn("HP:29",result)
			self.assertIn("Equipped",result)
			self.assertNotIn("of 75",result)
