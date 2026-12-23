import os
import subprocess
import unittest
from unittest.mock import patch

from nhwiki import split
from nhwiki.play import is_game


class SplitTests(unittest.TestCase):
	def test_detection(self):
		self.assertEqual(split.detect(dict(TMUX="socket", KITTY_WINDOW_ID="1")), "tmux")
		self.assertEqual(split.detect(dict(WEZTERM_PANE="0")), "wezterm")
		self.assertEqual(split.detect(dict(KITTY_WINDOW_ID="7")), "kitty")
		self.assertEqual(split.detect(dict(TERM_PROGRAM="iTerm.app", ITERM_SESSION_ID="x")), "iterm2")
		for key in ("SSH_TTY", "STY", "SSH_CONNECTION"):
			self.assertIsNone(split.detect({key:"x", "KITTY_WINDOW_ID":"1"}))

	def test_non_game(self):
		for flag in ("-s", "-v", "--version", "-wtty", "--help"):
			self.assertFalse(is_game([flag]))
		self.assertTrue(is_game(["-u","Ada"]))

	@patch("nhwiki.split.invoke")
	@patch.dict(os.environ, {"KITTY_WINDOW_ID":"7", "WEZTERM_PANE":"0"}, clear=True)
	def test_command_arguments(self, invoke):
		cmd = ["/path with spaces/python", "-I", "helper"]
		split.open_pane("kitty", cmd, "tag", 180)
		args = invoke.call_args.args
		self.assertIn("--keep-focus", args)
		self.assertIn("--next-to=id:7", args)
		self.assertEqual(list(args[-3:]), cmd)
		split.open_pane("wezterm", cmd, "tag", 180)
		self.assertEqual(invoke.call_args_list[-2].args, ("wezterm","cli","split-pane",
			"--pane-id","0","--right","--percent","33","--",*cmd))
		invoke.assert_called_with("wezterm","cli","activate-pane","--pane-id","0")

	@patch.dict(os.environ, {"TMUX_PANE":"%4"}, clear=True)
	@patch("nhwiki.split.invoke", return_value="%4-tag")
	def test_reuse_tmux(self, invoke):
		split.open_pane("tmux", ["reader"], "tag", 180)
		self.assertEqual(invoke.call_count, 1)

	@patch("os.get_terminal_size", return_value=os.terminal_size((180,40)))
	@patch("nhwiki.split.open_pane", side_effect=subprocess.TimeoutExpired("kitty",8))
	@patch("sys.stderr")
	def test_fallback(self, stderr, pane, size):
		with patch.dict(os.environ, {"NHWIKI_SPLIT":"0"}):
			for mode in ("auto","off"):
				split.start(mode, [], "wiki", "state", "Hero")
			size.assert_not_called()
			split.start("kitty", [], "wiki", "state", "Hero")
			pane.assert_called_once()
			self.assertIn("nhwiki --manual -i tracker", stderr.write.call_args_list[0].args[0])

	@patch.dict(os.environ, {}, clear=True)
	@patch("os.get_terminal_size", return_value=os.terminal_size((180,40)))
	@patch("shutil.which", return_value="/bin/tmux")
	@patch("builtins.input", return_value="y")
	@patch("os.execvp", side_effect=SystemExit)
	def test_offer_tmux(self, execute, prompt, which, size):
		args = ["--live","--custom-layout","--character","Ada","--","-u","Ada"]
		with self.assertRaises(SystemExit):
			split.start("auto", args, "wiki", "state", "Ada")
		self.assertEqual(execute.call_args.args[1][-8:], ["play", *args])
