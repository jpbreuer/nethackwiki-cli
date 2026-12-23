import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nhwiki import companion, events, innate, live, tracker
from nhwiki.runs import Runs


class CompanionTests(unittest.TestCase):
	def setUp(self):
		root = tempfile.TemporaryDirectory()
		self.addCleanup(root.cleanup)
		self.runs = Runs(Path(root.name) / "state")
		self.state = dict(
			stats=["Dlvl:4 HP:5 Xp:3/100 T:400"],
			race="Elf",
			role="Wizard",
			rules="5.0",
			items=[],
			equipped=[],
		)
		self.mon = events.Monitor()

	def scan(self, *lines):
		self.mon.scan(lines, self.state["stats"])
		self.state.update(self.mon.payload())
		companion.ingest(self.runs, self.state)

	def view(self, name):
		return "\n".join(tracker.panel(self.runs, name, self.state).lines)

	def change(self, cmd, term):
		tracker.change(self.runs, cmd, term, observed=self.state)

	def test_meal_and_loss(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		self.runs.trait("Telepathy", True)
		self.scan("You finish eating the floating eye corpse.", "You feel a strange mental acuity.")
		self.assertIn("floating eye", self.view("meals"))
		self.assertIn("[x] Telepathy (message)", self.view("intrinsics"))
		self.scan("Your senses fail!")
		self.assertIn("[x] Telepathy · possible loss", self.view("intrinsics"))
		self.change("meals", "clear Telepathy")
		self.assertNotIn("possible loss", self.view("intrinsics"))
		self.assertEqual(self.runs.snapshot()["intrinsics"], ["Telepathy"])

	def test_next(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		self.assertIn("XL 4 · Sleep resistance", self.view("abilities"))
		self.state["stats"] = ["Xp:4"]
		self.assertEqual(innate.upcoming(self.state), "Next XL 15 · Warning (Wizard)")
		self.state["stats"] = ["HD:5"]
		self.assertNotIn("Next XL", self.view("abilities"))

	def test_equipment(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		self.state["equipped"] = ["uncursed shield of reflection"]
		self.assertIn("Reflection · only known source", self.view("gear"))
		self.state["equipped"].append("amulet of reflection")
		self.assertIn("Reflection · possible backup", self.view("gear"))
		self.state["equipped"] = []
		self.assertNotIn("Reflection ·", self.view("gear"))

	def test_prayer_completion_once(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		self.scan("You begin praying to Anhur.")
		self.assertIsNone(self.runs.snapshot()["prayer"])
		for _ in range(3):
			self.scan("You begin praying to Anhur. You finish your prayer.")
		self.assertEqual(self.runs.snapshot()["prayers"], [400])
		self.change("prayers", "interval 900")
		self.state["stats"] = ["T:1100"]
		self.assertIn("reminder in 200", self.view("prayers"))
		self.assertIn("Atheist · broken", self.view("conducts"))
		self.scan("You finish your prayer.")
		self.assertEqual(self.runs.snapshot()["prayers"], [400])

	def test_levels(self):
		self.change("dungeon", "branch Mines")
		self.change("dungeon", "add stash")
		self.change("dungeon", "add Sokoban 4 | altar")
		self.assertIn("Mines 4\n1. stash", self.view("dungeon"))
		self.assertIn("Sokoban 4\n2. altar", self.view("dungeon"))
		self.change("dungeon", "delete 1")
		self.assertNotIn("1. stash", self.view("dungeon"))
		self.runs.switch("Other")
		self.assertNotIn("1. altar", self.view("dungeon"))
		self.runs.switch("Hero")
		self.assertIn("1. altar", self.view("dungeon"))

	def test_genocides(self):
		self.change("genocides", "plan master lich")
		self.change("genocides", "plan mind flayer")
		self.scan("Wiped out all master liches.")
		self.assertIn(
			"Wiped out\nmaster liches\n\nStill planned\nmind flayer", self.view("genocides")
		)
		self.assertIn("Genocideless · broken", self.view("conducts"))

	def test_conduct(self):
		self.scan(
			"Voluntary challenges:",
			"You have gone without food.",
			"You have never hit with a wielded weapon.",
		)
		for name in ("Foodless", "Vegetarian", "Vegan", "Weaponless"):
			self.assertIn(name + " · kept at T:400", self.view("conducts"))
		self.assertIn("Pacifist · unknown", self.view("conducts"))
		self.change("conducts", "broken Vegan")
		self.assertIn("Vegan · broken", self.view("conducts"))
		self.assertIn("Vegetarian · kept", self.view("conducts"))

	def test_context(self):
		db = sqlite3.connect(":memory:")
		self.addCleanup(db.close)
		db.execute("CREATE TABLE pages(title,folded)")
		db.executemany(
			"INSERT INTO pages VALUES(?,?)", [(n, n.lower()) for n in ("Grid bug", "Long sword")]
		)
		self.scan("The grid bug bites you!")
		self.state["items"] = ["uncursed +1 long sword", "unknown appearance"]
		self.assertEqual(companion.nearby(self.state, db), ["Grid bug", "Long sword"])

	def test_reopen_and_reset(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		with patch.dict(os.environ, HOME=str(self.runs.path.parent)):
			pub = live.Publisher("Hero", auto=True)
			pub.monitor.scan(["You finish your prayer."], ["T:25"])
			pub.update(["T:25"], [], [])
			state = live.read("Hero")
			companion.ingest(self.runs, state)
			companion.ingest(Runs(self.runs.path), state)
			self.assertEqual(self.runs.snapshot()["prayers"], [25])
			self.change("reset", "")
			companion.ingest(self.runs, state)
			self.assertIsNone(self.runs.snapshot()["prayer"])
			pub.close()
