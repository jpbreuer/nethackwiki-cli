from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from nhwiki import companion, dashboard, events, field, tracker
from nhwiki.layout import cell_width
from nhwiki.runs import Runs


class DashboardTests(unittest.TestCase):
	def setUp(self):
		root = tempfile.TemporaryDirectory()
		self.addCleanup(root.cleanup)
		self.runs = Runs(Path(root.name) / "runs")
		self.mon = events.Monitor()
		self.state = dict(
			stats=["Dlvl:4 HP:9(15) Pw:2(3) AC:5 Xp:3/20 T:55"],
			race="Elf",
			role="Wizard",
			items=[],
			equipped=[],
		)

	def observe(self, *lines):
		self.mon.scan(lines, self.state["stats"])
		self.state.update(self.mon.payload())
		companion.ingest(self.runs, self.state)
		return self.runs.snapshot()

	def test_overview_and_manual_override(self):
		data = self.observe(
			"The Dungeons of Doom:",
			"   Level 2:",
			"The Gnomish Mines:",
			"   Level 4: <- You are here.",
		)
		self.assertEqual(companion.level(self.state, data), "Mines 4")
		self.observe("You return to the Dungeons of Doom.")
		self.assertEqual(self.runs.snapshot()["detected_branch"], "Dungeons")
		companion.change(self.runs, "dungeon", "branch Mines", self.state)
		data = self.observe("You enter Sokoban.")
		self.assertEqual(companion.level(self.state, data), "Mines 4")
		companion.change(self.runs, "dungeon", "branch clear", self.state)
		self.assertEqual(companion.level(self.state, self.runs.snapshot()), "Sokoban 4")

	def test_inferred_vs_reported(self):
		data = self.observe("You hit the goblin! You kill the goblin! You finish eating the egg.")
		for name in ("Pacifist", "Weaponless", "Foodless", "Vegan"):
			self.assertEqual(data["conducts"][name][0], "check")
		self.assertNotIn("Vegetarian", data["conducts"])
		data = self.observe("Voluntary challenges:", "You have never hit with a wielded weapon.")
		self.assertEqual(data["conducts"]["Weaponless"][0], "kept")

	def test_wish_prompt_is_not_success(self):
		self.observe("For what do you wish?")
		self.assertNotIn("Wishless", self.observe("Never mind.").get("conducts", {}))
		self.observe("For what do you wish?")
		data = self.observe("i - a lamp.")
		self.assertEqual(data["conducts"]["Wishless"][0], "check")

	def test_map_area_and_candidates(self):
		edge = "l" + "q" * 80 + "k"
		lines = ["You kill the goblin!", edge, *(["x" + " " * 80 + "x"] * 21), edge]
		area = field.map_area(lines)
		self.assertEqual(area, (2, 1))

		def cell(ch, fg="default"):
			return SimpleNamespace(data=ch, fg=fg, bold=False)

		grid = [[cell(" ") for x in range(90)] for y in range(24)]
		grid[2][1] = cell("@")
		grid[2][3] = cell("f", "brightwhite")
		grid[2][84] = cell("D", "red")
		screen = SimpleNamespace(buffer=grid, cursor=SimpleNamespace(x=1, y=2))
		self.mon.scan(lines, self.state["stats"], screen)
		self.assertEqual(self.mon.sightings, [["f", "white", 1]])
		screen.cursor.x = 0
		self.assertEqual(field.sightings(screen,area),[["f","white",1]])
		self.mon.scan(["Your sack is empty. Do what with it?"], self.state["stats"], screen, area)
		self.assertEqual(self.mon.sightings, [["f", "white", 1]])
		self.assertIn("kitten", dashboard.possible("f", "white"))
		self.assertNotIn("tiger", dashboard.possible("f", "white"))
		self.assertIn("tiger", dashboard.possible("f", "default"))

	def test_bag_lifetime(self):
		data = self.observe(
			"xxContents of the sack:             x",
			"xx  an uncursed potion of sickness x",
			"xx  3 food rations                 x",
			"xxmqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqj",
		)
		self.assertEqual(len(data["bags"]["sack"][1]), 2)
		self.observe("You move.")
		self.assertIn("sack", Runs(self.runs.path).snapshot()["bags"])
		self.assertEqual(self.observe("Your sack is empty.")["bags"]["sack"][1], [])
		companion.change(self.runs, "bags", "forget sack", self.state)
		self.assertFalse(self.observe("Your sack is empty.")["bags"])
		self.observe("Contents of your sack:", "  a dagger")
		self.runs.reset()
		self.assertNotIn("bags", self.runs.snapshot())

	def test_responsive_summary(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		data = self.observe("The newt bites you!")
		for width in (23, 39, 80, 112):
			panel = tracker.panel(self.runs, "dashboard", self.state, width=width)
			self.assertIn("HP 9/15", panel.lines[1])
			self.assertTrue(all(cell_width(line) <= width for line in panel.lines[:-2]))
			self.assertEqual(len(panel.choices), 14)
			self.assertEqual(panel.choices[6], "monsters")
