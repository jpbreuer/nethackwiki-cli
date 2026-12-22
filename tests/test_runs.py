"""Character data must survive wiki replacement, restarts and multiple sessions."""

import os
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from nhwiki.runs import Runs, TRAITS


class RunTests(unittest.TestCase):
	def setUp(self):
		tmp = TemporaryDirectory()
		self.addCleanup(tmp.cleanup)
		self.path = Path(tmp.name) / "offline #1" / "characters.sqlite3"
		self.runs = Runs(self.path)

	def test_read_only_until_first_change(self):
		self.assertEqual(self.runs.snapshot(), dict(name="Hero", bookmarks=[], notes=[],
			intrinsics=[], protection=None, prayer=None))
		self.assertEqual(self.runs.names(), ["Hero"])
		self.assertFalse(self.path.parent.exists())
		self.runs.note("Shop on level 2")
		if os.name == "posix":
			self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
		self.assertEqual(Runs(self.path).snapshot()["notes"], ["Shop on level 2"])

	def test_bookmark_order_sections_and_removal(self):
		for target in ("Wand#Use", "Wand", "Wand#Use", "Wand#Generation"):
			self.runs.bookmark(target)
		self.assertEqual(Runs(self.path).snapshot()["bookmarks"], ["Wand#Use", "Wand", "Wand#Generation"])
		self.runs.unbookmark("Wand")
		with self.assertRaises(ValueError):
			self.runs.unbookmark("Wand")
		self.assertEqual(self.runs.snapshot()["bookmarks"], ["Wand#Use", "Wand#Generation"])

	def test_numbered_multiline_notes(self):
		self.runs.note("Buy food")
		self.runs.note("Drink?")
		self.runs.edit_note(2, "Fountain on 5\nDon't drink!")
		for index in (0, -1, True, 3, "1"):
			with self.subTest(index=index), self.assertRaises(ValueError):
				self.runs.delete_note(index)
		self.runs.delete_note(1)
		self.assertEqual(Runs(self.path).snapshot()["notes"], ["Fountain on 5\nDon't drink!"])

	def test_traits_toggle_set_and_clear(self):
		for name in reversed(TRAITS):
			self.runs.trait(name)
		self.runs.trait("Telepathy", True)
		self.assertEqual(Runs(self.path).snapshot()["intrinsics"], list(TRAITS))
		self.runs.trait("Telepathy", False)
		self.runs.trait("Telepathy", False)
		self.runs.trait("Speed")
		got = self.runs.snapshot()["intrinsics"]
		self.assertNotIn("Telepathy", got)
		self.assertNotIn("Speed", got)
		self.assertIn("Fire resistance", got)
		for field in ("protection", "prayer"):
			for value in (12, 0, None):
				self.runs.set_value(field, value)
				self.assertEqual(Runs(self.path).snapshot()[field], value)

	def test_invalid_changes_do_not_damage_records(self):
		run = self.runs
		run.note("Keep me")
		before = run.snapshot()
		for method, args in (
			(run.trait, ("Made-up property",)), (run.trait, ("Speed", 1)), (run.note, ("  ",)),
			(run.edit_note, (1, "")), (run.switch, ("  ",)), (run.reset, ("",)),
			(run.set_value, ("notes", 4)), (run.set_value, ("prayer", -1)),
			(run.set_value, ("protection", True)), (run.set_value, ("prayer", 1.5)),
		):
			with self.subTest(method=method.__name__, args=args), self.assertRaises(ValueError):
				method(*args)
		self.assertEqual(Runs(self.path).snapshot(), before)

	def test_switch_persists_and_reset_only_affects_current_character(self):
		run = self.runs
		run.switch("  Éowyn  ", new=True)
		run.note("Buy protection")
		first = run.snapshot()
		self.assertEqual(first["name"], "Éowyn")
		run.switch("Sam")
		empty = run.snapshot()
		run.note("Check stash")
		run.bookmark("Altar")
		run.trait("Speed")
		run.set_value("prayer", 345)
		run.set_value("protection", 4)
		second = run.snapshot()
		for action in (lambda: run.switch("ÉOWYN", new=True), lambda: run.reset(" éowyn ")):
			with self.assertRaises(ValueError):
				action()
			self.assertEqual(Runs(self.path).snapshot(), second)
		run.switch("éOwYn")
		self.assertEqual(Runs(self.path).snapshot(), first)
		run.switch("sam")
		self.assertEqual(run.snapshot(), second)
		run.reset("Merry")
		self.assertEqual(Runs(self.path).snapshot(), dict(empty, name="Merry"))
		self.assertEqual(run.names(), ["Merry", "Éowyn"])
		run.switch("Éowyn")
		self.assertEqual(run.snapshot(), first)

	def test_character_name_must_fit_one_line(self):
		self.runs.switch("A" * 80)
		for invalid in ("A" * 81, "A\nB", "A\t", "\rB", "A\x1b", "A\x00"):
			for action in (self.runs.switch, self.runs.reset):
				with self.subTest(name=invalid, action=action.__name__), self.assertRaises(ValueError):
					action(invalid)
		self.assertEqual(Runs(self.path).names(), ["A" * 80])

	def test_simultaneous_first_writes(self):
		start = Barrier(4, timeout=5)

		def add_note(text):
			run = Runs(self.path)
			start.wait()
			run.note(text)

		with ThreadPoolExecutor(max_workers=4) as pool:
			list(pool.map(add_note, "abcd"))
		self.assertCountEqual(self.runs.snapshot()["notes"], "abcd")

	def test_concurrent_sessions_keep_changes_and_pin_the_character(self):
		other = Runs(self.path)
		self.runs.note("First")
		other.note("Second")
		other.switch("Sam")
		self.runs.note("Third")
		self.assertEqual(self.runs.snapshot()["notes"], ["First", "Second", "Third"])
		self.assertEqual(Runs(self.path).name, "Sam")
		self.assertEqual(other.snapshot()["notes"], [])

	def test_reset_invalidates_an_old_session_even_for_the_same_name(self):
		self.runs.note("Old run")
		old = Runs(self.path)
		self.runs.reset()
		self.runs.note("New run")
		for action in (old.snapshot, old.reset, lambda: old.note("Stale")):
			with self.assertRaises(ValueError):
				action()
		old.switch("Hero")
		self.assertEqual(old.snapshot()["notes"], ["New run"])

	def test_unrelated_files_are_untouched(self):
		self.path.parent.mkdir()
		for raw in (b"", b"Unrelated file"):
			self.path.write_bytes(raw)
			with self.assertRaises(ValueError):
				Runs(self.path)
			with self.assertRaises(ValueError):
				self.runs.note("Do not insert")
			self.assertEqual(self.path.read_bytes(), raw)
		self.path.unlink()
		with closing(sqlite3.connect(self.path)) as db:
			db.execute("CREATE TABLE pages(title TEXT)")
		before = self.path.read_bytes()
		with self.assertRaises(ValueError):
			self.runs.reset()
		self.assertEqual(self.path.read_bytes(), before)
