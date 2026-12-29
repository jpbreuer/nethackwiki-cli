"""Full-screen terminal UI. Imported only for interactive terminals."""

import curses
import os
import sqlite3

from . import render, companion, live
from .guide import GUIDE
from .interactive import initial_command
from .layout import Layout, cell_width, clip
from .reader import Reader


INTRO = """Read NetHackWiki offline

Type an article title or a command at the prompt below.

  price wand 200 12      Check a quote (price for help)
  bag of holding         Open an article
  search lizard stoning  Search the wiki
  titles wand of         Search titles and aliases
  character Ada          Start or resume a character
  kit                    Check your ascension kit
  tracker                Check intrinsics and kit (Ctrl+R)

Ctrl+B saves this page. Ctrl+L lists bookmarks. Ctrl+R opens the tracker.

Use ↑ and ↓ to select an underlined link or a result.
Press Enter or → to follow it. Press ← to return.
In an article, type /text and Enter, then n or N to move between hits.
Press ? or F1 for help. Type q and Enter to quit."""


def available():
	if os.environ.get("TERM", "") in ("", "dumb", "unknown"):
		return False
	try:
		curses.setupterm()
	except curses.error:
		return False
	return bool(curses.tigetstr("cup"))


def get_key(window):
	key = window.get_wch()
	if key != "\x1b":
		return key
	# Some terminals send normal cursor sequences even in application keypad
	# mode. Curses may return those as separate characters.
	window.timeout(45)
	try:
		prefix = window.get_wch()
		if prefix not in ("[", "O"):
			curses.unget_wch(prefix)
			return key
		code = window.get_wch()
		if prefix == "[" and code == "1" and window.get_wch() == "1" and window.get_wch() == "~":
			return curses.KEY_F1
		return {"A": curses.KEY_UP, "B": curses.KEY_DOWN, "C": curses.KEY_RIGHT,
			"D": curses.KEY_LEFT, "H": curses.KEY_HOME, "F": curses.KEY_END,
			"P": curses.KEY_F1}.get(code, key)
	except curses.error:
		return key
	finally:
		window.timeout(-1)


class Terminal:
	def __init__(self, window, db, limit):
		self.window = window
		self.reader = Reader(db, limit)
		self.command = ""
		self.cursor = 0
		self.help_top = 0
		self.topic = 0
		self.link_style = curses.A_UNDERLINE
		self.match_style = curses.A_BOLD | curses.A_UNDERLINE
		if curses.has_colors() and "NO_COLOR" not in os.environ:
			try:
				curses.use_default_colors()
				curses.init_pair(1, curses.COLOR_CYAN, -1)
				self.link_style |= curses.color_pair(1)
				curses.init_pair(2, curses.COLOR_YELLOW, -1)
				self.match_style = curses.A_BOLD | curses.color_pair(2)
			except curses.error:
				pass  # Underlining and reverse video also work in monochrome.

	def write(self, y, x, text, style=0):
		# Leave the last column free. A resize can also occur mid-frame.
		text = clip(render.clean(text).replace("\n", " "), self.columns - 1 - x)
		if text and 0 <= y < self.rows:
			try:
				self.window.addstr(y, x, text, style)
			except curses.error:
				pass

	def help_key(self, key):
		height = self.reader.height
		if key in ("\x1b", "?", curses.KEY_F1, "\x07", "q"):
			self.reader.help_open = False
			self.help_top = self.topic = 0
		elif key in (curses.KEY_RIGHT, curses.KEY_LEFT):
			self.topic = (self.topic + (1 if key == curses.KEY_RIGHT else -1)) % len(GUIDE)
			self.help_top = 0
		elif isinstance(key, str) and key in "123456789" and int(key) <= len(GUIDE):
			self.topic = int(key) - 1
			self.help_top = 0
		elif key in (curses.KEY_NPAGE, " ", curses.KEY_DOWN):
			self.help_top += height if key != curses.KEY_DOWN else 1
		elif key in (curses.KEY_PPAGE, curses.KEY_UP):
			self.help_top = max(0, self.help_top - (1 if key == curses.KEY_UP else height))
		elif key == curses.KEY_HOME:
			self.help_top = 0

	def highlight(self, parts, style):
		r = self.reader
		for row, start, end in parts:
			if r.view.top <= row < r.view.top + r.height:
				line = r.layout.lines[row]
				self.write(row - r.view.top + 1, cell_width(line[:start]), line[start:end], style)

	def content(self):
		r = self.reader
		if r.help_open or not r.view:
			text = GUIDE[self.topic][1] if r.help_open else INTRO
			lines = Layout(text, [], r.width).lines
			self.help_top = min(self.help_top, max(0, len(lines) - r.height))
			for i, line in enumerate(lines[self.help_top:self.help_top + r.height]):
				self.write(i + 1, 0, line, curses.A_BOLD if line.startswith("  ") else 0)
			return
		top = r.view.top
		for i, line in enumerate(r.layout.lines[top:top + r.height]):
			if r.view.kind=="dashboard" and top+i<2:
				self.write(i+1, 0, line, curses.A_BOLD)
			else:
				self.write(i + 1, 0, line, curses.A_BOLD if line.startswith("##") else 0)
		for link in r.layout.links:
			if link.parts[0][0] >= top + r.height:
				break
			if r.view.kind=="dashboard":
				row,start,end=link.parts[0]
				line = r.layout.lines[row]
				label = " ".join(line.split()[:2])
				self.highlight([(row,start,min(end,start+len(label)))],self.link_style)
			else:
				self.highlight(link.parts, self.link_style)
		if r.finding:
			start = r.layout.ranges[top][0]
			end = r.layout.ranges[min(top + r.height, len(r.layout.lines)) - 1][1]
			for i, a, b in r.finding.visible(start, end):
				style = self.match_style
				if i == r.finding.index:
					style |= curses.A_REVERSE
				self.highlight(r.layout.parts(a, b), style)
		if r.selected and not (r.finding and r.finding.pinned):
			self.highlight(r.selected.parts, curses.A_REVERSE | curses.A_BOLD)

	def draw(self):
		r = self.reader
		self.rows, self.columns = self.window.getmaxyx()
		self.window.erase()
		if self.rows < 6 or self.columns < 24:
			self.write(0, 0, "Enlarge the terminal")
			self.window.refresh()
			return
		r.resize(self.columns - 1, self.rows - 4)
		r.show()  # A failed command may have dismissed a menu.
		title = r.view.title if r.view else "Offline"
		if r.view and r.view.kind == "article" and r.view.target in r.saved:
			title = "★ " + title
		if r.help_open:
			title = f"Help {self.topic + 1}/{len(GUIDE)}  ·  {GUIDE[self.topic][0]}"
		prefix = "Manual  ·  " if live.manual_only() and not title.startswith("Manual ") else ""
		header = f" nhwiki  ·  {prefix}{title}"
		if r.runs and not r.help_open and (not r.view or r.view.kind in ("article", "results")):
			header += f"  ·  {r.runs.name}"
		if r.observed and not r.help_open:
			header += "  ·  Live"
		position = ""
		if r.view and not r.help_open:
			total = len(r.layout.lines)
			position = f" {r.view.top + 1}–{min(total, r.view.top + r.height)}/{total} "
		if cell_width(header + position) > r.width:
			header = f" {title}"
		if cell_width(header + position) > r.width:
			position = ""
		if cell_width(header) > r.width:
			header = clip(header, r.width - 1) + "…"
		self.write(0, 0, header + " " * (r.width - cell_width(header + position)) + position, curses.A_REVERSE)
		self.content()
		if r.help_open:
			self.write(self.rows - 3, 0, f"←/→ topics    1–{len(GUIDE)} choose    1 index", curses.A_BOLD)
			self.write(self.rows - 2, 0, "↑/↓ scroll    PgUp/PgDn scroll by screen")
			self.write(self.rows - 1, 0, "Esc, ? or F1 close help")
			self.window.refresh()
			return
		elif r.view:
			if r.selected:
				status = f"↳ {r.selected.target}   ·   {r.view.focus + 1} of {len(r.layout.links)}"
			else:
				status = "No links on this screen"
			if r.resetting:
				status = "Type yes to confirm or no to cancel."
				hint = "Enter confirm answer   Esc cancel"
			elif r.view.kind == "price":
				status = "price options · price quiz"
				hint = "← back  Space more  q"
			elif r.view.kind == "tracker":
				hint = "price  ↑↓ Enter  ← back"
			elif r.view.kind == "dashboard":
				hint = "↑↓ select   Enter details   ← back   F2 dashboard"
			elif r.view.kind == "kit":
				hint = "↑↓ select  Enter toggle  → articles  ← back  kit help"
			elif r.view.kind == "intrinsics":
				hint = "↑↓ select   Enter toggle   ← back   Ctrl+R tracker"
			elif r.view.kind == "notes":
				status = "note TEXT   ·   notes edit N TEXT   ·   notes delete N"
				hint = "← back   Ctrl+R tracker   Space more"
			elif r.finding:
				status = r.finding.status + ("   ↳ " + r.selected.target if r.selected else "")
				hint = "n/N matches   Esc clear   / find   ↑↓ links   ← back"
			elif r.view.kind == "article":
				hint = "↑↓ Enter  ← back  / find  Ctrl+B save  Ctrl+L list  Ctrl+R tracker"
			else:
				hint = "/ search   ↑↓ select   Enter/→ open   ← back  Space more  q"
		else:
			status, hint = "NetHackWiki contributors", "Type a title or /search, then press Enter"
		help_key = "F1" if self.command else "?"
		hint = f"{help_key} help   {hint}"
		self.write(self.rows - 3, 0, r.message or status, curses.A_BOLD)
		self.write(self.rows - 2, 0, hint)
		prefix = "nhwiki> "
		if self.command.startswith("/"):
			prefix = "Find here> " if r.view and r.view.kind == "article" else "Search wiki> "
		left = self.command[:self.cursor]
		while cell_width(left) >= r.width - len(prefix):
			left = left[1:]
		self.write(self.rows - 1, 0, prefix + left + self.command[self.cursor:])
		try:
			self.window.move(self.rows - 1, cell_width(prefix + left))
			self.window.refresh()
		except curses.error:
			pass

	def key(self, key):
		r = self.reader
		r.message = ""
		if key == curses.KEY_RESIZE:
			self.window.clear()
			return True
		if key == "\x04" and not self.command:
			return False
		if r.help_open:
			self.help_key(key)
			return True
		if key in (curses.KEY_F1, "\x07") or (key == "?" and not self.command):
			r.help()
			return True
		if r.resetting and key == "\x1b":
			self.command = ""
			self.cursor = 0
			return r.execute("no")
		if not self.command and not r.resetting:
			shortcut = {"\x02": "bookmark", "\x0c": "bookmarks", "\x12": "tracker", "\x14": "dashboard", curses.KEY_F2: "dashboard"}.get(key)
			if shortcut:
				return r.execute(shortcut)
		if not self.command and r.finding:
			if key in ("n", "N"):
				r.repeat(1 if key == "n" else -1)
				return True
			if key == "\x1b":
				return r.execute("clear")

		if key in ("\r", "\n", curses.KEY_ENTER):
			command, self.command = self.command.strip(), ""
			self.cursor = 0
			if command:
				return r.execute(command)
			r.follow()
		elif key in ("\x1b", "\x15"):
			self.command = ""
			self.cursor = 0
		elif key in ("\x08", "\x7f", curses.KEY_BACKSPACE, curses.KEY_DC) and self.command:
			index = self.cursor if key == curses.KEY_DC else self.cursor - 1
			if 0 <= index < len(self.command):
				self.command = self.command[:index] + self.command[index + 1:]
				self.cursor = index
		elif self.command and key in (curses.KEY_LEFT, curses.KEY_RIGHT):
			self.cursor = max(0, min(len(self.command), self.cursor + (1 if key == curses.KEY_RIGHT else -1)))
		elif key in (curses.KEY_UP, curses.KEY_BTAB):
			r.step(-1)
		elif key in (curses.KEY_DOWN, "\t"):
			r.step(1)
		elif key == curses.KEY_RIGHT:
			if r.menu and r.menu.kind == "kit" and r.selected:
				return r.execute(f"kit open {r.menu.focus + 1}")
			r.follow()
		elif key in (curses.KEY_LEFT, curses.KEY_BACKSPACE, "\x08", "\x7f"):
			r.move(True)
			r.show()
		elif key == curses.KEY_NPAGE or (key == " " and not self.command):
			r.turn(1)
		elif key == curses.KEY_PPAGE:
			r.turn(-1)
		elif key in (curses.KEY_HOME, curses.KEY_END):
			if self.command:
				self.cursor = 0 if key == curses.KEY_HOME else len(self.command)
			elif r.view:
				r.scroll(0 if key == curses.KEY_HOME else r.last_top)
		elif isinstance(key, str) and key.isprintable():
			self.command = self.command[:self.cursor] + key + self.command[self.cursor:]
			self.cursor += 1
		return True


def _loop(window, db, initial, limit):
	if hasattr(curses, "set_escdelay"):
		curses.set_escdelay(75)
	terminal = Terminal(window, db, limit)
	while True:
		try:
			if initial:
				command, initial = initial_command(initial), ""
				terminal.reader.execute(command)
			terminal.draw()
			r = terminal.reader
			poll = r.watching is not False and r.runs is not None
			window.timeout(750 if poll else -1)
			try:
				key = get_key(window)
			except curses.error:
				if poll and r.poll_live() and r.menu and r.menu.kind in ("live", "tracker", "kit", "intrinsics", *companion.PAGES):
					r.panel(r.menu.kind)
				continue
			if not terminal.key(key):
				return 0
		except (ValueError, sqlite3.Error, OSError) as exc:
			terminal.reader.notify(str(exc))
		except (KeyboardInterrupt, EOFError):
			return 0


def run(db, initial, limit):
	return curses.wrapper(_loop, db, initial, limit)
