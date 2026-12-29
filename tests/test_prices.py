import sqlite3
import tempfile
import unittest
from nhwiki.prices import lookup, quotes
from nhwiki.interactive import Browser, initial_command

class Prices(unittest.TestCase):
	def test_browser(self):
		tmp = tempfile.TemporaryDirectory()
		self.addCleanup(tmp.cleanup)
		db = sqlite3.connect(tmp.name + "/wiki.db")
		self.addCleanup(db.close)
		b = Browser(db, 10)
		b.execute(initial_command("price wand 200 12"))
		self.assertIn("Base 150", " ".join(b.menu.lines))
		self.assertIn("Base 200", " ".join(b.menu.lines))
		b.execute("price scroll 10 sell")
		self.assertIn("identify", b.menu.lines)
		self.assertIsNone(b.menu.parent)

	def test_factors(self):
		self.assertEqual([q[0] for q in quotes(20,18,False,True,True)], [24,32])
		self.assertIn("healing",lookup("potions 27"))
		self.assertIn("uncursed water",lookup("potion 5"))
		self.assertIn("No match",lookup("ring 1"))
		self.assertIn("Base 150",lookup("wand 38 sell tourist"))
		with self.assertRaises(ValueError):
			lookup("ring 100 31")
