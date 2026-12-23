import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nhwiki import live, play


class PlayTests(unittest.TestCase):
	def test_local_layout(self):
		with tempfile.TemporaryDirectory() as home, patch.dict(os.environ,
				HOME=home, TERM_PROGRAM="iTerm.app", TMUX="", STY=""):
			path = Path(home)/".local/lib/nhwiki/iterm-layout"
			self.assertIsNone(play.iterm_layout([]))
			path.parent.mkdir(parents=True)
			path.touch(mode=0o700)
			self.assertEqual(play.iterm_layout(["-u", "Ada"]), str(path))
			for arg in ("--version", "-s", "-wtty", "--nethackrc=file"):
				self.assertIsNone(play.iterm_layout([arg]))
			for key in ("TMUX", "STY", "TERM_PROGRAM"):
				with patch.dict(os.environ, {key: "other"}):
					self.assertIsNone(play.iterm_layout([]))

	def screen(self, border):
		def row(left, right):
			return border + left.ljust(80) + border * 2 + right.ljust(60) + border
		h = "q" if border == "x" else "─"
		edge = border + h * 80 + border * 2 + h * 60 + border
		return [
			row("Private game message", "Weapons"),
			row(".........@", " a) blessed quarterstaff (weapon in hands)"),
			row("", " b) dagger (alternate weapon; not wielded)"),
			row("", "Armor"),
			row("", " c) cloak of magic resistance (being worn)"),
			edge if border else "",
			row("[Ada the Mage] St:17 Dx:15 Co:14 In:18 Wi:12 Ch:10", ""),
			row("Dlvl:2 HP:12(18) Pw:20(20) AC:2", ""),
		]

	def test_visible_only(self):
		for border in ("x","│",""):
			with self.subTest(border=border):
				data = play.snapshot(self.screen(border))
				self.assertNotIn("Private", str(data))
				self.assertNotIn("...", str(data))
				self.assertEqual(len(data[1]), 3)
				self.assertEqual(data[2], ["blessed quarterstaff", "cloak of magic resistance"])

	def test_unknown_layout_and_missing_pack(self):
		self.assertIsNone(play.snapshot(["Inventory", " a) potion"]))
		data = play.snapshot([s[:80] for s in self.screen("")])
		self.assertEqual(data[1:3], ([], []))
		self.assertIn("Stats only", data[3])

	def test_clipped_items_are_not_guessed(self):
		lines = self.screen("")
		lines[0] = lines[0][:80] + "Weapons    [1-40 of 50}"
		lines[4] = lines[4][:80] + " c) cloak of magic resistance (be"
		data = play.snapshot(lines)
		self.assertIn("clipped", data[3])
		self.assertEqual(data[2], ["blessed quarterstaff"])

	def test_auto_connection_is_per_profile(self):
		self.addCleanup(live.manual.reset, live.manual.set(False))
		from nhwiki.interactive import Browser
		from nhwiki.runs import Runs
		with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"HOME":home}):
			browser = Browser.__new__(Browser)
			browser.runs = Runs(Path(home)/"runs")
			browser.observed = {}
			browser.watching = None
			pub = live.Publisher("Hero", auto=True)
			pub.update(["HP:10"], [], [])
			self.assertTrue(browser.poll_live())
			self.assertEqual(browser.observed["stats"], ["HP:10"])
			browser.runs.switch("Other")
			self.assertTrue(browser.poll_live())
			self.assertFalse(browser.observed)
			pub.close()
			self.assertFalse(pub.file.exists())
