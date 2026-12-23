import io
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from nhwiki import cli, interactive, live, play, split


class ManualTests(unittest.TestCase):
	def setUp(self):
		tmp = tempfile.TemporaryDirectory()
		self.addCleanup(tmp.cleanup)
		self.wiki = Path(tmp.name)/"wiki"
		env = patch.dict(os.environ, HOME=tmp.name, NHWIKI_STATE=tmp.name+"/state",
			NHWIKI_MANUAL="", NHWIKI_DB=str(self.wiki))
		env.start()
		self.addCleanup(env.stop)

	@patch("nhwiki.live.read", side_effect=AssertionError)
	def test_shell(self, read):
		with redirect_stdout(io.StringIO()) as output:
			for cmd in ("intrinsic fire on", "kit 1", "note stash", "tracker", "kit", "intrinsics",
					"dungeon add Mines | stash", "reset --yes"):
				self.assertEqual(cli.main(["--manual", *cmd.split()]), 0)
		self.assertIn("[x] Fire resistance", output.getvalue())
		self.assertIn("stash", output.getvalue())
		self.assertTrue(live.manual_only())

	@patch.dict(os.environ, NHWIKI_MANUAL="1")
	@patch("nhwiki.live.read", side_effect=AssertionError)
	def test_interactive(self, read):
		db = sqlite3.connect(self.wiki)
		self.addCleanup(db.close)
		with redirect_stdout(io.StringIO()):
			reader = interactive.Browser(db, 10)
			reader.track("live", "on")
			reader.track("new", "Ada")
			reader.panel("dashboard")
			self.assertEqual(reader.menu.kind, "tracker")
			self.assertNotIn("live", reader.menu.choices)
			reader.choose("3")
			reader.choose("1")
			reader.track("note", "altar")
			again = interactive.Browser(db, 10)
			self.assertFalse(again.poll_live())
			self.assertEqual(again.runs.snapshot()["notes"], ["altar"])
			self.assertEqual(len(again.runs.snapshot()["intrinsics"]), 1)

	@patch("os.isatty", return_value=True)
	@patch("shutil.which", return_value="/bin/nethack")
	@patch("nhwiki.live.read", side_effect=AssertionError)
	@patch("nhwiki.innate.rules", side_effect=AssertionError)
	@patch("nhwiki.live.Publisher", side_effect=AssertionError)
	@patch("nhwiki.split.start")
	@patch("os.execv")
	def test_direct_launch(self, execute, start, *_):
		play.launch(["--character","Ada","--","-u","Val"], self.wiki)
		execute.assert_called_once_with("/bin/nethack", ["/bin/nethack","-u","Val"])
		self.assertTrue(start.call_args.kwargs["manual"])

	@patch("os.get_terminal_size", return_value=os.terminal_size((180,40)))
	@patch.dict(os.environ, TMUX="test")
	@patch("nhwiki.split.open_pane")
	def test_separate_pane(self, pane, size):
		for manual in (False, True):
			split.start("tmux", [], self.wiki, "state", "Ada", manual=manual)
		first, second = pane.call_args_list
		self.assertEqual(first.args[1][-3:], ["--live","-i","dashboard"])
		self.assertNotEqual(first.args[2], second.args[2])
		self.assertEqual(second.args[1][-3:], ["--manual","-i","tracker"])

	def test_existing_game(self):
		game = live.Publisher("Hero", auto=True)
		game.update(["T:932"], ["a key"], [])
		before = game.file.read_bytes()
		with redirect_stdout(io.StringIO()) as output:
			self.assertEqual(cli.main(["tracker"]), 0)
		self.assertNotIn("T:932", output.getvalue())
		self.assertEqual(before, game.file.read_bytes())
		with redirect_stdout(io.StringIO()) as output:
			self.assertEqual(cli.main(["--live", "tracker"]), 0)
		self.assertIn("T:932", output.getvalue())

	def test_no_implicit_opt_in(self):
		with redirect_stdout(io.StringIO()), patch("nhwiki.live.read", side_effect=AssertionError):
			db = sqlite3.connect(self.wiki)
			self.addCleanup(db.close)
			reader = interactive.Browser(db, 10)
			reader.track("live", "on")
			reader.panel("dashboard")
			self.assertFalse(reader.watching)
			self.assertEqual(reader.menu.kind, "tracker")
			self.assertEqual(cli.main(["intrinsics"]), 0)

	def test_require_exact_flag(self):
		from contextlib import redirect_stderr
		with redirect_stderr(io.StringIO()):
			for args in (["play","--liv"], ["--liv","tracker"], ["play","--live","--manual"],
					["--live","--manual","tracker"]):
				with self.assertRaises(SystemExit) as result:
					cli.main(args)
				self.assertEqual(result.exception.code, 2)
			with patch.dict(os.environ, NHWIKI_MANUAL="1"), self.assertRaises(SystemExit):
				cli.main(["--live","tracker"])

	@patch("os.isatty", return_value=True)
	@patch("shutil.which", return_value="/bin/nethack")
	@patch("nhwiki.live.read", side_effect=AssertionError)
	@patch("nhwiki.live.Publisher", side_effect=AssertionError)
	@patch("nhwiki.innate.rules", side_effect=AssertionError)
	@patch("nhwiki.play.iterm_layout", return_value="/layout")
	@patch("os.execve")
	def test_local_layout_does_not_inherit_tracking(self, execute, *_):
		with patch.dict(os.environ, NHWIKI_LIVE="Hero", NHWIKI_LIVE_AUTO="1", NHWIKI_RULES="5"):
			play.launch(["--no-split"], self.wiki)
		path, argv, env = execute.call_args.args
		self.assertEqual(argv, ["/layout", "/bin/nethack"])
		self.assertEqual(env["NHWIKI_SPLIT"], "0")
		self.assertFalse({"NHWIKI_LIVE", "NHWIKI_LIVE_AUTO", "NHWIKI_RULES"} & env.keys())

	@patch("os.isatty", return_value=True)
	@patch("shutil.which", return_value="/bin/nethack")
	@patch("nhwiki.live.Publisher", side_effect=AssertionError)
	@patch("nhwiki.live.read", side_effect=AssertionError)
	def test_bundled_layout_without_publisher(self, *_):
		try:
			import pyte
		except ImportError:
			self.skipTest("requires pyte")
		flag = self.wiki.parent/".config/nhwiki/custom-layout"
		with patch("nhwiki.terminal.run", return_value=0) as run, patch("os.execv") as native:
			for args in (["--custom-layout"], []):
				play.launch(["--no-split", *args], self.wiki)
				self.assertIsNone(run.call_args.args[1].publisher)
				flag.parent.mkdir(parents=True, exist_ok=True)
				flag.touch()
			self.assertEqual(run.call_count, 2)
			play.launch(["--native","--no-split"], self.wiki)
			native.assert_called_once()
