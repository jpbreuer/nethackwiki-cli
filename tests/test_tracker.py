"""Exercise the same saved run through the shell, line prompt and full screen."""

import json
import os
import unittest
from unittest.mock import Mock, patch

from nhwiki import store
from tests import test_cli, test_interactive, test_screen, test_update


class TrackerTests(unittest.TestCase):
	command = test_cli.CliTests.command
	session = test_interactive.InteractiveTests.session

	def setUp(self):
		test_cli.CliTests.setUp(self)
		self.state = self.path.with_name("my runs.sqlite3")
		env = patch.dict(os.environ, {"NHWIKI_STATE": str(self.state)})
		env.start()
		self.addCleanup(env.stop)

	def profile(self):
		return json.loads(self.command("--json", "tracker"))

	def test_bookmarks_resolve_aliases_and_sections_across_sessions(self):
		wiki = self.path.read_bytes()
		self.assertEqual(self.profile()["name"], "Hero")
		self.assertFalse(self.state.exists())
		for query in ("FW", "fake wand", "Rare", "FW#rare cases"):
			self.command("bookmark", query)
		self.assertTrue(self.state.exists())
		self.assertEqual(self.profile()["bookmarks"], ["Fake wand", "Fake wand#rare_cases"])
		self.assertIn("Hold it.", self.command("bookmarks", "1"))
		self.command("unbookmark", "1")
		out = self.session("bookmarks", "1", "unbookmark", "q")
		self.assertIn("Zap bats.", out)
		self.assertNotIn("Hold it.", out)
		self.assertEqual(self.profile()["bookmarks"], [])
		self.assertEqual(self.path.read_bytes(), wiki)

	def test_default_state_follows_the_wiki_even_through_a_symlink(self):
		os.environ.pop("NHWIKI_STATE")
		alias = self.path.with_name("alias.sqlite3")
		alias.symlink_to(self.path)
		self.command("--db", str(alias), "new", "Ada")
		self.session("note Stairs", "q", args=("-i", "--db", str(alias)))
		self.assertEqual(self.profile()["notes"], ["Stairs"])
		self.assertEqual(self.profile()["name"], "Ada")

	def test_invalid_state_does_not_block_the_wiki(self):
		os.environ["NHWIKI_STATE"] = str(self.path)
		before = self.path.read_bytes()
		self.command("reset", "--yes", code=1)
		self.assertIn("Hold it.", self.session("open FW", "tracker", "q"))
		self.assertEqual(self.path.read_bytes(), before)

	def test_bookmarks_follow_titles_across_an_offline_wiki_update(self):
		self.command("bookmark", "FW")
		self.command("bookmark", "Dot")
		self.command("note", "Keep the wand")
		before = self.profile()
		source = self.path.with_name("new.xml")
		source.write_bytes(test_update.DUMP)
		self.command("update", str(source))
		self.assertIn("A test item.", self.command("bookmarks", "1"))
		self.command("bookmarks", "2", code=1)  # Dot disappeared from the wiki.
		self.assertEqual(self.profile(), before)
		self.command("unbookmark", "2")
		self.assertEqual(self.profile()["bookmarks"], ["Fake wand"])

	def test_save_and_clear_intrinsics_protection_and_prayer(self):
		self.session("character Ann Lee", "open Rare", "bookmark", "note Stash on 5",
			"intrinsics", "2", "protection 0", "prayer 2500", "q")
		self.command("intrinsic", "fire", "on")
		self.command("intrinsic", "Fire", "resistance", "on")
		self.assertEqual(self.profile(), dict(name="Ann Lee", notes=["Stash on 5"],
			bookmarks=["Fake wand#rare_cases"], intrinsics=["Fire resistance", "Cold resistance"],
			protection=0, prayer=2500))
		self.command("intrinsic", "cold", "off")
		self.command("intrinsic", "fire")
		self.command("protection", "clear")
		self.command("prayer", "clear")
		data = self.profile()
		self.assertEqual(data["intrinsics"], [])
		self.assertIsNone(data["protection"])
		self.assertIsNone(data["prayer"])

	def test_pick_a_saved_character_from_the_tracker(self):
		self.session("character Rowan", "note First run", "new Morgan", "note Second run", "q")
		names = json.loads(self.command("characters", "--json"))
		self.session("tracker", "4", str(names.index("Rowan") + 1), "q")
		self.assertEqual(self.profile()["notes"], ["First run"])
		self.session("characters", str(names.index("Morgan") + 1), "q")
		self.assertEqual(self.profile()["notes"], ["Second run"])

	def test_edit_notes_and_reject_invalid_changes(self):
		self.command("note", "Shop on 6")
		self.command("note", "Revisit fountain")
		self.session("notes edit 2 Fountain on 7", "notes delete 1", "q")
		self.assertIn("Fountain on 7", self.command("notes"))
		before = self.profile()
		self.assertEqual(before["notes"], ["Fountain on 7"])
		for command in (("notes", "delete", "0"), ("intrinsic", "telep"), ("prayer", "-1"),
			("bookmark", "Missing"), ("bookmark", "FW#unknown"), ("unbookmark", "1")):
			with self.subTest(command=command):
				self.command(*command, code=1)
				self.assertEqual(self.profile(), before)

	def test_new_switch_and_reset_only_the_active_character(self):
		self.command("character", "Rowan")
		self.command("bookmark", "Dot")
		first = self.profile()
		self.command("new", "Morgan")
		empty = self.profile()
		self.assertEqual(empty["bookmarks"], [])
		self.session("bookmark FW", "note Shop", "intrinsic speed", "protection 4", "prayer 987", "q")
		second = self.profile()
		self.command("new", "rowan", code=1)
		self.command("reset", code=1)
		self.assertEqual(self.profile(), second)
		self.session("reset", "no", "q")
		self.assertEqual(self.profile(), second)
		self.session("reset", "yes", "q")
		self.assertEqual(self.profile(), empty)
		self.command("character", "rowan")
		self.assertEqual(self.profile(), first)
		self.command("reset", "Raven", "--yes")
		self.assertEqual(self.profile(), dict(empty, name="Raven"))

	def terminal(self):
		db = store.connect(self.path)
		self.addCleanup(db.close)
		window = Mock()
		window.getmaxyx.return_value = (24, 80)
		with patch.object(test_screen.curses, "has_colors", return_value=False):
			self.ui = test_screen.screen.Terminal(window, db, 10)
		return self.ui.reader

	type_command = test_screen.ScreenTests.type_command

	@unittest.skipUnless(test_screen.curses, "Python was built without curses")
	def test_tracker_back_refreshes_counts_and_preserves_search(self):
		reader = self.terminal()
		self.type_command("FW")
		self.type_command("/bats")
		article = reader.view
		self.ui.key("\x02")
		self.assertIn("Fake wand", reader.saved)
		self.ui.key("\x12")
		self.ui.key(test_screen.curses.KEY_DOWN)
		self.ui.key(test_screen.curses.KEY_DOWN)
		self.ui.key("\r")
		self.ui.key("\r")
		self.ui.key(test_screen.curses.KEY_LEFT)
		self.assertEqual(reader.view.kind, "tracker")
		self.assertIn("Fire resistance", "\n".join(reader.view.lines))
		self.assertEqual(reader.selected.target, "intrinsics")
		self.ui.key(test_screen.curses.KEY_LEFT)
		self.assertIs(reader.view, article)
		self.assertEqual(reader.finding.query, "bats")
		self.type_command("character Ada")
		self.assertNotIn("Fake wand", reader.saved)

	@unittest.skipUnless(test_screen.curses, "Python was built without curses")
	def test_rejected_reset_keeps_the_reader_usable(self):
		self.command("character", "Rowan")
		self.command("new", "Morgan")
		self.command("note", "Keep me")
		before = self.profile()
		self.terminal()
		self.ui.draw()
		self.type_command("FW")
		self.ui.draw()
		with self.assertRaises(ValueError):
			self.type_command("reset Rowan")
			self.ui.draw()
			self.type_command("yes")
		self.ui.draw()  # The terminal redraws immediately after reporting an error.
		self.assertEqual(self.profile(), before)

	@unittest.skipUnless(test_screen.curses, "Python was built without curses")
	def test_bookmark_keys_open_a_saved_section_and_go_back(self):
		self.session("open Dot", "bookmark", "q")
		reader = self.terminal()
		self.type_command("Rare")
		self.ui.key("\x02")  # Ctrl+B
		self.type_command("Pray")
		self.ui.key("\x0c")  # Ctrl+L
		self.ui.key(test_screen.curses.KEY_DOWN)
		self.ui.key("\r")
		self.assertEqual(reader.view.title, "Fake wand")
		self.assertIn("Zap bats.", reader.view.lines)
		self.assertNotIn("Hold it.", reader.view.lines)
		self.ui.key(test_screen.curses.KEY_LEFT)
		self.assertEqual(reader.view.title, "Pray")

	@unittest.skipUnless(test_screen.curses, "Python was built without curses")
	def test_tracker_help_checklist_and_cancel_reset(self):
		self.command("note", "[1] Altar\n[2] Stairs")
		reader = self.terminal()
		self.ui.key("\x12")  # Ctrl+R
		tracker = reader.view
		self.assertIsNotNone(tracker)
		self.ui.key("?")
		self.assertTrue(reader.help_open)
		self.ui.key("\x1b")
		self.assertIs(reader.view, tracker)
		self.type_command("notes")
		self.ui.draw()  # Brackets in user text must not be treated as menu links.
		self.type_command("intrinsics")
		self.ui.key(test_screen.curses.KEY_DOWN)
		self.ui.key("\r")
		before = self.profile()
		self.assertEqual(before["intrinsics"], ["Cold resistance"])
		self.type_command("reset")
		self.ui.key("\x1b")
		self.assertEqual(self.profile(), before)
		self.ui.key("\x12")
		self.assertEqual(reader.view.title, tracker.title)

	def test_kit_template_is_independent_of_progress(self):
		self.command("kit","add","Cure | Fake wand | Rare")
		self.command("kit","rename","1","Door")
		self.command("kit","append","1","Fake wand")
		self.command("kit","edit","1","1","Rare")
		self.command("kit","drop","1","2")
		self.command("kit","remove","2")
		self.command("kit","1","on")
		self.command("kit","save","Plan A")
		self.assertTrue(self.profile()["kit"][0]["done"])
		self.command("new","Another")
		self.session("kits","1","q")
		row=self.profile()["kit"][0]
		self.assertEqual(row,dict(label="Door",items=["Rare","Credit card","Fake wand"],done=False))
		self.session("reset","yes","q")
		self.assertEqual(json.loads(self.command("--json","kits")),["Plan A"])
		self.assertNotIn("kit", self.profile())

	@unittest.skipUnless(test_screen.curses, "requires curses")
	def test_kit_follow_and_back(self):
		reader=self.terminal()
		self.type_command("kit edit 1 1 Fake wand")
		self.ui.key("\r")
		self.assertTrue(self.profile()["kit"][0]["done"])
		self.ui.key(test_screen.curses.KEY_RIGHT)
		self.ui.key("\r")
		self.assertEqual(reader.view.title,"Fake wand")
		self.ui.key(test_screen.curses.KEY_LEFT)
		self.ui.key(test_screen.curses.KEY_LEFT)
		self.assertEqual(reader.view.kind,"kit")

	def test_live_is_optional_and_distinct(self):
		from nhwiki import live
		with patch.dict(os.environ, {"HOME":str(self.state.parent)}):
			pub=live.Publisher("Hero")
			pub.update(["HP:8"],["+0 cloak of magic resistance","uncursed skeleton key"],["+0 cloak of magic resistance"])
			self.assertNotIn("[+]",self.session("kit","q"))
			out=self.session("live on","kit","intrinsics","q",args=("--live","-i"))
			self.assertIn("[+] Unlocking tool",out)
			self.assertIn("[+] Magic resistance (gear)",out)
			self.assertNotIn("kit",self.profile())
			self.command("intrinsic","mr","on")
			pub.close()
			self.assertFalse(live.read("Hero"))
			self.assertEqual(self.profile()["intrinsics"],["Magic resistance"])

	def test_template_confirmation_and_cancel(self):
		self.session("kit save Start","kit 1","kit use Start","no","q")
		self.assertTrue(self.profile()["kit"][0]["done"])
		self.session("kits","1","yes","q")
		self.assertFalse(self.profile()["kit"][0]["done"])

	@unittest.skipUnless(test_screen.curses, "requires curses")
	def test_live_status_is_not_a_menu_choice(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		with patch.dict(os.environ, {"HOME":str(self.state.parent)}):
			pub=live.Publisher("Hero")
			pub.update(["[Hero the Evoker] St:11","HP:9"],[],[])
			reader=self.terminal()
			self.type_command("live on")
			self.assertIsNone(reader.selected)
			self.type_command("tracker")
			self.assertEqual(len(reader.layout.links),18)
			self.type_command("live off")
			self.assertFalse(reader.watching)
			pub.close()

	@unittest.skipUnless(test_screen.curses, "requires curses")
	def test_companion_navigation_and_removal_warning(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		with patch.dict(os.environ, HOME=str(self.state.parent)):
			pub = live.Publisher("Hero",auto=True)
			pub.monitor.scan(["The frost bat bites you!"], ["T:14"])
			pub.update(["T:14"],["wand"],["cloak of magic resistance"])
			reader=self.terminal()
			self.ui.key("\x12")
			self.type_command("15")
			self.assertEqual(reader.view.kind,"nearby")
			self.ui.key("\r")
			self.assertEqual(reader.view.title,"Frost bat")
			self.ui.key(test_screen.curses.KEY_LEFT)
			self.assertEqual(reader.view.kind,"nearby")
			pub.update(["T:15"],["wand"],[])
			self.assertTrue(reader.poll_live())
			self.assertIn("Magic resistance",reader.message)
			pub.close()

	@unittest.skipUnless(test_screen.curses, "requires curses")
	def test_dashboard_return_and_resize(self):
		from nhwiki import live
		self.addCleanup(live.manual.reset, live.manual.set(False))
		reader=self.terminal()
		self.ui.key(test_screen.curses.KEY_F2)
		self.ui.draw()
		self.assertEqual(reader.view.kind,"dashboard")
		self.assertEqual(reader.selected.target,"gear")
		self.ui.key(test_screen.curses.KEY_DOWN)
		self.ui.key("\r")
		self.assertEqual(reader.view.kind,"abilities")
		self.ui.key(test_screen.curses.KEY_LEFT)
		self.ui.window.getmaxyx.return_value=(23,34)
		self.ui.draw()
		self.assertEqual(reader.view.kind,"dashboard")
		self.assertEqual(reader.selected.target,"abilities")
