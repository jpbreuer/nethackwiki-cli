import tempfile
import unittest
from pathlib import Path

from nhwiki import innate, tracker
from nhwiki.runs import Runs, TRAITS


def game(race="Elf", role="Wizard", level=1, version="5.0"):
	return dict(race=race, role=role, rules=version, stats=[f"Dlvl:20 Xp:{level}/1500"])


class InnateTests(unittest.TestCase):
	def test_identity(self):
		self.assertEqual(innate.identify(["│Welcome to NetHack! You are a chaotic male orcish │",
			"│Rogue.│"]), ("Orc", "Rogue"))
		self.assertEqual(innate.identify(["Hello Ada, the dwarven Valkyrie, welcome back to NetHack!"]),
			("Dwarf", "Valkyrie"))
		self.assertEqual(innate.identify(["You are an Evoker, a level 1 male elven Wizard."]),
			("Elf", "Wizard"))
		self.assertEqual(innate.identify(["You are a Rogue, level 9 female human."]), ("Human", "Rogue"))
		self.assertIsNone(innate.identify(["Alice the Evoker St:18", "A male elven Wizard approaches."]))

	def test_all_thresholds(self):
		self.assertEqual((len(innate.RACES), len(innate.ROLES)), (5, 13))
		for role, table in innate.ROLES.items():
			for name, threshold in table.items():
				self.assertIn(name, TRAITS)
				self.assertIn(name, innate.grants(game("Human", role, threshold))[1])
				if threshold > 1:
					self.assertNotIn(name, innate.grants(game("Human", role, threshold-1))[1])

	def test_version_and_aliases(self):
		for version, expected in (("3.6", {"Speed", "Stealth"}), ("5.0", {"Searching"}), ("", set())):
			self.assertEqual(set(innate.grants(game("Human", "Archeologist", 1, version))[1]), expected)
		self.assertIn("Stealth", innate.grants(game("Human", "Valkyrie", 1, "3.6"))[1])
		self.assertNotIn("Stealth", innate.grants(game("Human", "Valkyrie"))[1])
		self.assertIn("Warning", innate.grants(game("Gnome", "Cavewoman", 15))[1])
		self.assertIn("Fire resistance", innate.grants(game("Human", "Priestess", 20))[1])
		self.assertIn("Jumping", innate.grants(game("Human", "Knight"))[1])

	def test_level_and_drain(self):
		state = game()
		for status, sleep in (("Dlvl:9 Exp:4", True), ("Xp:3/60", False), ("HD:7", False)):
			state["stats"] = [status]
			self.assertEqual("Sleep resistance" in innate.grants(state)[1], sleep)
		self.assertEqual(len(innate.grants(game("Orc", "Barbarian"))[1]["Poison resistance"]), 2)

	def test_live_sources_never_change_manual_checks(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		with tempfile.TemporaryDirectory() as d:
			runs = Runs(Path(d)/"runs")
			runs.trait("Speed", True)
			before = runs.snapshot()
			state = dict(game("Human", "Monk", 11), equipped=["speed boots"])
			lines = tracker.panel(runs, "intrinsics", state).lines
			self.assertIn("[9] [x] Speed (Monk XL 1, gear)", lines)
			self.assertIn("[1] [+] Fire resistance (Monk XL 11)", lines)
			state["stats"] = ["Xp:10"]
			self.assertIn("[1] [ ] Fire resistance", tracker.panel(runs, "intrinsics", state).lines)
			self.assertIn("[9] [x] Speed", tracker.panel(runs, "intrinsics").lines)
			self.assertEqual(runs.snapshot(), before)
