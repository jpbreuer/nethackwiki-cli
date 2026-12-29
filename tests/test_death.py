import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nhwiki import companion, events, interactive, live, runs


class DeathTests(unittest.TestCase):
	def setUp(self):
		tmp = tempfile.TemporaryDirectory()
		self.addCleanup(tmp.cleanup)
		self.path = Path(tmp.name)/"state"
		env = patch.dict(os.environ, HOME=tmp.name, NHWIKI_STATE=str(self.path), NHWIKI_MANUAL="")
		env.start()
		self.addCleanup(env.stop)
		self.addCleanup(live.manual.reset, live.manual.set(False))
		self.profile = runs.Runs(self.path)
		self.db = sqlite3.connect(Path(tmp.name)/"wiki")
		self.addCleanup(self.db.close)

	def test_death_while_meals_open(self):
		ui = interactive.Browser(self.db, 10)
		pub = live.Publisher("Hero", auto=True)
		pub.runs = self.profile
		pub.monitor.scan(["You finish eating the yellow mold corpse."], ["T:636"])
		pub.update(["HP:9(27) T:636"], [], [])
		ui.panel("meals")
		self.assertIn("yellow mold", str(ui.menu.lines))
		pub.monitor.scan(["Do you want to see what you had when you died? [ynq]"], [])
		pub.update(["HP:0(27) T:636"], [], [])
		self.assertTrue(ui.poll_live())
		ui.panel("meals")
		self.assertFalse(ui.observed)
		self.assertNotIn("yellow mold", str(ui.menu.lines))
		self.assertFalse(ui.poll_live())
		self.assertEqual(len(self.profile.names()), 2)
		self.profile.switch("Hero (run 1)")
		self.assertIn("yellow mold", str(self.profile.snapshot()["meals"]))
		pub.close()

	def test_restore_and_life_save(self):
		m = events.Monitor()
		m.scan(["Hello Ada, welcome back to NetHack!", "You die... But wait..."], ["HP:0(20) T:1"])
		self.assertFalse(m.started or m.ended)
		self.profile.note("stash")
		companion.ingest(self.profile, m.payload())
		self.assertEqual(self.profile.snapshot()["notes"], ["stash"])

	def test_missed_death_and_new_character(self):
		with self.profile._edit() as data:
			data.update(cursor=["old",80], meals=[[1,"meal","old"]], effects={"Speed":"gain"},
				bags={"sack":[1,["wand"]]}, kit=[dict(label="Light",items=["lamp"],done=True)])
		m = events.Monitor()
		m.scan(["Hello Ada, welcome to NetHack! You are a lawful human Valkyrie."], ["T:1"])
		for _ in range(2):
			companion.ingest(self.profile, m.payload())
		data = self.profile.snapshot()
		self.assertFalse({"meals","effects","bags"} & data.keys())
		self.assertFalse(data["kit"][0]["done"])
		self.assertEqual(len(self.profile.names()),2)

	def test_short_death_frame(self):
		ui = interactive.Browser(self.db,10)
		self.profile.note("before")
		ui.panel("tracker")
		pub = live.Publisher("Hero",auto=True)
		pub.runs = self.profile
		pub.monitor.scan(["You were level 2 with a maximum of 27 hit points when you died."], [])
		pub.update([],[],[])
		pub.close()
		self.assertTrue(ui.poll_live())
		ui.panel("tracker")
		self.assertNotIn("before", str(ui.menu.lines))
		self.assertIn("Hero (run 1)", str(ui.menu.lines))
