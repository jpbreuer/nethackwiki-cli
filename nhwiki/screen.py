"""Full-screen terminal UI. Imported only for interactive terminals."""

import curses
import os

from . import render
from .interactive import HELP, initial_command
from .layout import cell_width, clip
from .reader import Reader


INTRO = """Read NetHackWiki offline

Type an article title or a command at the prompt below.

  bag of holding         Open an article
  /lizard stoning        Search article text
  titles wand of         Search titles and aliases

Use ↑ and ↓ to select an underlined link or a result.
Press Enter or → to follow it. Press ← to return.
Type help for commands or q to quit."""

KEY_HELP = """Keyboard controls

  ↑ ↓  or Shift-Tab / Tab     Select the previous or next link
  Enter or →                  Follow the highlighted link
  ← or Backspace              Go back
  Space / Page Down / Page Up Scroll by a screen
  Home / End                  Jump to the top or bottom
  Esc                         Clear a command or dismiss help

Type a command and press Enter. Numbers still open menu items.
""" + HELP.replace("next or Enter / prev", "next / prev         ")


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
		return {"A": curses.KEY_UP, "B": curses.KEY_DOWN, "C": curses.KEY_RIGHT,
			"D": curses.KEY_LEFT, "H": curses.KEY_HOME, "F": curses.KEY_END}.get(code, key)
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
		self.link_style = curses.A_UNDERLINE
		if curses.has_colors() and "NO_COLOR" not in os.environ:
			try:
				curses.use_default_colors()
				curses.init_pair(1, curses.COLOR_CYAN, -1)
				self.link_style |= curses.color_pair(1)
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

	def content(self):
		r = self.reader
		if r.help_open or not r.view:
			text = KEY_HELP if r.help_open else INTRO
			lines = render.wrap(text, r.width).splitlines()
			self.help_top = min(self.help_top, max(0, len(lines) - r.height))
			for i, line in enumerate(lines[self.help_top:self.help_top + r.height]):
				self.write(i + 1, 0, line, curses.A_BOLD if i + self.help_top == 0 else 0)
			return
		top = r.view.top
		for i, line in enumerate(r.layout.lines[top:top + r.height]):
			self.write(i + 1, 0, line, curses.A_BOLD if line.startswith("##") else 0)
		for i, link in enumerate(r.layout.links):
			if link.parts[0][0] >= top + r.height:
				break
			style = curses.A_REVERSE | curses.A_BOLD if i == r.view.focus else self.link_style
			for row, start, end in link.parts:
				if top <= row < top + r.height:
					line = r.layout.lines[row]
					self.write(row - top + 1, cell_width(line[:start]), line[start:end], style)

	def draw(self):
		r = self.reader
		self.rows, self.columns = self.window.getmaxyx()
		self.window.erase()
		if self.rows < 6 or self.columns < 24:
			self.write(0, 0, "Enlarge the terminal")
			self.window.refresh()
			return
		r.resize(self.columns - 1, self.rows - 4)
		title = "Help" if r.help_open else r.view.title if r.view else "Offline"
		header = f" nhwiki  ·  {title}"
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
			status, hint = "Help", "Esc return   PgUp/PgDn scroll"
		elif r.view:
			if r.selected:
				status = f"↳ {r.selected.target}   ·   {r.view.focus + 1} of {len(r.layout.links)}"
			else:
				status = "No links on this screen"
			hint = "↑↓ select   Enter/→ open   ← back   Space more   / search   help   q quit"
			if r.width < len(hint):
				hint = "↑↓ select  Enter open  ← back  Space more"
		else:
			status, hint = "NetHackWiki contributors", "Type a title or /search, then press Enter"
		self.write(self.rows - 3, 0, r.message or status, curses.A_BOLD)
		self.write(self.rows - 2, 0, hint)
		prefix = "nhwiki> "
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
			if key in (curses.KEY_NPAGE, " ", curses.KEY_DOWN):
				self.help_top += r.height if key != curses.KEY_DOWN else 1
			elif key in (curses.KEY_PPAGE, curses.KEY_UP):
				self.help_top = max(0, self.help_top - (1 if key == curses.KEY_UP else r.height))
			else:
				r.help_open = False
				self.help_top = 0
			return True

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
		elif key == curses.KEY_F1:
			r.help()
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
			if not terminal.key(get_key(window)):
				return 0
		except ValueError as exc:
			terminal.reader.notify(str(exc))
		except (KeyboardInterrupt, EOFError):
			return 0


def run(db, initial, limit):
	return curses.wrapper(_loop, db, initial, limit)
