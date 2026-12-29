"""Opt-in observation of the game launched by this process."""
import argparse
import os
import re
import shutil
import sys
from contextlib import suppress
from pathlib import Path

from . import live, tracker, innate
from .runs import Runs

ATTRIBUTES = re.compile(r"\bSt:.*\bDx:.*\bCo:")
HEALTH = re.compile(r"\bHP:\s*\d+\(\d+\).*\bPw:.*\bAC:")
ITEM = re.compile(r"^\s*([a-zA-Z$#])\)\s+(.+)")
SLOT = re.compile(
	r" \((?:being worn|weapon in |wielded|on (?:left|right) |in quiver|at the ready|"
	r"tethered to |embedded in your skin)"
)
GROUPS = {"Weapons", "Armor", "Armour", "Rings", "Amulets", "Tools", "Comestibles",
	"Food", "Potions", "Scrolls", "Spellbooks", "Wands", "Gems", "Coins", "Rocks",
	"Miscellaneous", "Gems/Stones", "Venoms", "Boulders/Statues"}


def inventory(lines):
	items, equipped = [], []
	for line in lines:
		match = ITEM.match(line)
		if not match:
			continue
		raw = match[2].strip()
		name = raw.partition(" (")[0]
		items.append(name)
		if SLOT.search(raw):
			equipped.append(name)
	return items, equipped


def snapshot(lines):
	"""Read only recognized horizontal status and permanent inventory areas."""
	for i in range(len(lines)-1):
		status = lines[i]
		if not ATTRIBUTES.search(status) or not HEALTH.search(lines[i+1]):
			continue
		# Some curses builds emit the alternate character set as x/q.
		border = int(status.startswith(("│", "x", "|")) and i > 0
			and lines[i-1][1:10] in ("─"*9, "q"*9, "-"*9))
		left = border
		width = 80
		if border:
			top = lines[i-1]
			width = len(top[1:]) - len(top[1:].lstrip("─q-"))
			if width < 40:
				continue
		start = left + width + border
		if border and status[start:start+1] in ("│", "x", "|"):
			start += 1
		# Keep inventory text and map fragments out of the status lines.
		stats = [line[left:left+width].strip() for line in lines[i:i+2]]
		if not HEALTH.search(stats[1]):
			continue
		end = -1 if border and start == width+3 else None
		side = [line[start:end].strip() for line in lines]
		headers = [line.split(" [")[0].strip() for line in side]
		if not any(header in GROUPS for header in headers):
			return stats, [], [], "Stats only. Enable perm_invent and widen the game pane for items."
		items, gear = inventory(side)
		cut = any(re.search(r"\[\d+-\d+ of \d+[}\]]", line) for line in side)
		notice = "Visible items only. Some names or equipment markers may be clipped." if cut else ""
		return stats, items, gear, notice
	return None


class Observer:
	"""The game remains usable if decoding or publishing fails."""
	def __init__(self, pyte, name):
		self.pyte = pyte
		self.publisher = live.Publisher(name, auto=True)
		self.error = False
		self.resize()

	def resize(self):
		width, height = os.get_terminal_size(0)
		self.screen = self.pyte.Screen(max(1, width), max(1, height))
		self.stream = self.pyte.ByteStream(self.screen)
		self.ready = False

	def feed(self, data):
		if not self.error:
			try:
				self.stream.feed(data)
			except Exception:
				self.error = True
				self.close()

	def refresh(self):
		if self.error:
			return
		try:
			lines = self.screen.display
			if not self.publisher.identity:
				self.publisher.identity = innate.identify(lines)
			result = snapshot(lines)
			self.publisher.monitor.scan(lines, result[0] if result else [], self.screen)
			if result:
				stats, items, gear, notice = result
				self.ready = True
				self.publisher.update(stats, items, gear, notice=notice)
			elif self.ready and self.publisher.last:
				prev = self.publisher.last
				self.publisher.update(prev["stats"],prev["items"],prev["equipped"],notice=prev["notice"])
			elif not self.ready:
				self.publisher.update([], [], [], notice="Waiting for horizontal NetHack status. Manual tracking is available.")
		except Exception:
			self.error = True
			self.close()

	def close(self):
		with suppress(OSError, ValueError, AttributeError):
			self.publisher.close()


def is_game(game):
	return not any(arg in ("-s", "-v") or arg.startswith(("-w", "--version", "--showpaths",
			"--help", "--usage", "--scores", "--windowtype", "--no-nethackrc", "--nethackrc"))
			for arg in game)


def iterm_layout(game):
	"""Use only an explicitly installed iTerm2 companion."""
	if os.environ.get("TERM_PROGRAM") != "iTerm.app" or os.getenv("TMUX") or os.getenv("STY"):
		return None
	if not is_game(game):
		return None
	layout = Path.home() / ".local/lib/nhwiki/iterm-layout"
	return str(layout) if layout.is_file() and os.access(layout, os.X_OK) else None


def launch(args, wiki):
	parser = argparse.ArgumentParser(prog="nhwiki play", allow_abbrev=False, description="Run NetHack with manual tracking. Use --live for automatic tracking.")
	live.tracking_options(parser)
	layouts = parser.add_mutually_exclusive_group()
	layouts.add_argument("--native", action="store_true", help="use NetHack's own layout")
	layouts.add_argument("--custom-layout", action="store_true", help="use the bundled curses layout with equipment and pack")
	panes = parser.add_mutually_exclusive_group()
	panes.add_argument("--split", choices=("auto","tmux","iterm2","kitty","wezterm"), default="auto")
	panes.add_argument("--no-split", dest="split", action="store_const", const="off", help="skip the companion pane")
	parser.add_argument("--character", metavar="NAME", help="nhwiki profile to use (default: current profile)")
	parser.add_argument("game", nargs=argparse.REMAINDER, help="pass game arguments after --")
	opts = parser.parse_args(args)
	token = live.select_mode(opts, parser)
	try:
		return _launch(opts, args, wiki)
	finally:
		live.manual.reset(token)


def _launch(opts, args, wiki):
	manual = live.manual_only()
	if os.name != "posix":
		raise ValueError("Play needs a POSIX terminal. Use nhwiki -i for manual tracking.")
	game = opts.game[1:] if opts.game[:1] == ["--"] else opts.game
	playing = is_game(game)
	layout = None if opts.native or opts.custom_layout else iterm_layout(game)
	custom = playing and not opts.native and not layout and (
		opts.custom_layout or (Path.home() / ".config/nhwiki/custom-layout").is_file()
	)
	if not layout and (custom or not manual):
		try:
			import pyte
			from . import terminal
		except ImportError:
			if custom:
				raise ValueError("Run pip install 'nhwiki[layout]' or use --native.") from None
			raise ValueError("Install the optional launcher with pip install 'nhwiki[live]'.") from None
	binary = shutil.which("nethack") or shutil.which("nethack", path="/usr/games")
	if not binary:
		raise ValueError("Install NetHack and put nethack on your PATH.")
	if not os.isatty(0) or not os.isatty(1):
		raise ValueError("Run nhwiki play in an interactive terminal.")
	runs = Runs(tracker.state_path(wiki))
	name = opts.character or runs.name
	if not manual and live.read(name):
		raise ValueError("That profile already has a live game. Use --character NAME for another.")
	if opts.character:
		runs.switch(opts.character)
	version = None if manual else innate.rules(binary)
	if custom:
		from . import adaptive
		env = adaptive.environment()
	elif layout:
		env = dict(os.environ, NHWIKI_SPLIT="0")
	if custom or layout:
		for key in ("NHWIKI_LIVE", "NHWIKI_LIVE_AUTO", "NHWIKI_RULES"):
			env.pop(key, None)
	if playing:
		from . import split
		split.start(opts.split, args, wiki, tracker.state_path(wiki), runs.name, manual=manual)
	if layout:
		if not manual:
			env.update(NHWIKI_LIVE=runs.name, NHWIKI_LIVE_AUTO="1", NHWIKI_RULES=version,
				NHWIKI_STATE=str(runs.path.resolve()))
		return os.execve(layout, [layout, binary, *game], env)
	if custom:
		publisher = None
		if not manual:
			publisher = live.Publisher(runs.name, auto=True)
			publisher.runs = runs
			publisher.rules = version
		grid = adaptive.ROWS, adaptive.COLS
		pane = adaptive.Pane(pyte.Screen(*reversed(grid)), publisher)
		return terminal.run([binary, *game], pane, env=env, grid=grid)
	if manual:
		return os.execv(binary, [binary, *game])
	observer = Observer(pyte, runs.name)
	observer.publisher.runs = runs
	observer.publisher.rules = version
	code = terminal.run([binary, *game], observer)
	if observer.error:
		print("Live tracking stopped. Your manual checks are unchanged.", file=sys.stderr)
	return code
