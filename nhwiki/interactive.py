"""Shared navigation and the plain prompt for terminals without cursor control."""

import shutil
import sqlite3
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import render, store, tracker, kit, live, companion
from .find import Find
from .guide import plain_help
from . import prices
from .runs import Runs


@dataclass
class View:
	title: str
	lines: list
	choices: list
	kind: str = "article"
	body: str = ""
	page: int = 0
	spans: tuple = ()
	top: int = 0
	focus: int = -1
	find: Optional[Find] = None
	target: str = ""
	parent: Optional["View"] = None
	return_to: Optional["View"] = None


class Browser:
	def __init__(self, db, limit):
		self.db = db
		self.limit = limit
		columns, rows = shutil.get_terminal_size() if sys.stdout.isatty() else (80, 24)
		self.width = max(32, min(columns - 1, 96))
		self.height = max(4, rows - 7)
		self.current = None
		self.menu = None
		self.past = []
		self.future = []
		self.runs = None
		self.watching = False if live.manual_only() else None
		self.observed = {}
		self.saved = set()
		try:
			self.refresh_bookmarks()
			self.poll_live()
		except (ValueError, OSError, sqlite3.Error):
			# A missing or damaged character file must not block article access.
			pass

	def load_runs(self):
		if self.runs is None:
			wiki = Path(self.db.execute("PRAGMA database_list").fetchone()[2])
			self.runs = Runs(tracker.state_path(wiki))
		return self.runs

	def refresh_bookmarks(self):
		self.saved = set(self.load_runs().snapshot()["bookmarks"])

	def visit(self, view):
		# Menus are temporary. Following a link records the article underneath it.
		if self.current:
			self.past.append(self.current)
		self.current = view
		self.menu = None
		self.future.clear()

	def move(self, backward):
		if backward and self.menu:
			self.menu = self.menu.parent
			if self.menu and self.menu.kind in ("tracker", "kit", "dashboard"):
				self.panel(self.menu.kind)
			return
		if backward and self.current and self.current.parent and self.current.parent.kind in ("kit-items","nearby","monsters","bags"):
			self.menu = self.current.parent
			self.current = self.current.return_to
			if self.current:
				self.past.pop()
			return
		source, dest = (self.past, self.future) if backward else (self.future, self.past)
		if not source:
			raise ValueError("Nothing to go back to." if backward else "Nothing to go forward to.")
		dest.append(self.current)
		self.current = source.pop()
		self.menu = None

	def article_text(self, row, body):
		return body, ()

	def notify(self, message):
		print(render.clean(message))

	def help(self):
		print(plain_help())

	def open(self, query, *, follow=False):
		row, body, links, anchor = store.lookup(self.db, query)
		title = row["title"]
		body, spans = self.article_text(row, body)
		text = body
		if anchor:
			try:
				text = render.select(body, anchor)
			except ValueError:
				if "#" in query and not follow:
					raise ValueError(f"No section named '{anchor}'. Type sections to list headings.") from None
				self.notify(f"Heading '{anchor}' is missing. Opening the full article.")
				anchor = ""
		if spans and text != body:
			start = body.index(text)
			spans = [(a - start, b - start, t) for a, b, t in spans if start <= a < b <= start + len(text)]
		target = tracker.destination(title, body, anchor)
		self.visit(View(title, self.article_lines(text), links, body=body, spans=tuple(spans), target=target))

	def article_lines(self, text):
		return render.wrap(text, self.width).splitlines() or ["No readable text in this article."]

	def search(self, command, term):
		if not term:
			raise ValueError(f"Type {command} followed by words to find.")
		full = command == "search"
		find = store.search if full else store.titles
		items = find(self.db, term, self.limit)
		if not items:
			raise ValueError("No matches. Try fewer words or a partial title with titles.")
		lines, targets = [], []
		for i, item in enumerate(items, 1):
			title = item["title"]
			targets.append(title)
			if not full and item["redirect"]:
				title += " → " + item["redirect"]
			lines.append(f"[{i}] {title}")
			if full:
				lines.append("    " + textwrap.shorten(item["snippet"], self.width - 4, placeholder="…"))
		self.visit(View(f"{command.capitalize()} · {term}", lines, targets, "results"))

	def article(self):
		if not self.current or self.current.kind != "article":
			raise ValueError("Open an article first.")
		return self.current

	def list_choices(self, command, term):
		article = self.article()
		if command == "links":
			values = article.choices
		else:
			values = [name for _, name in render.sections(article.body)]
		key = store.normalize(term).casefold()
		matches = [s for s in values if key in store.normalize(s).casefold()]
		if not matches:
			raise ValueError(f"No matching {command} in {article.title}.")
		title = f"{command.capitalize()} · {article.title}"
		lines = [f"[{i}] {name}" for i, name in enumerate(matches, 1)]
		self.menu = View(title, lines, matches, command)

	def choose(self, number):
		view = self.menu or self.current
		if not view or not view.choices:
			raise ValueError("Search or open an article to see numbered choices.")
		if not number.isdecimal() or len(number) > 8 or not 1 <= int(number) <= len(view.choices):
			raise ValueError(f"Choose a number from 1 to {len(view.choices)}.")
		target = view.choices[int(number) - 1]
		if view.kind in ("tracker","dashboard"):
			self.panel(target)
			self.menu.parent = view
			return
		if view.kind in ("intrinsics", "characters"):
			self.track("intrinsic" if view.kind == "intrinsics" else "character", target)
			return
		if view.kind == "kit":
			self.track("kit", number)
			return
		if view.kind == "kits":
			self.track("kit", "use " + target)
			return
		if view.kind in ("kit-items","nearby","monsters","bags"):
			previous = self.current
			self.open(target, follow=True)
			self.current.parent = view
			self.current.return_to = previous
			return
		if view.kind == "sections":
			target = self.current.title + "#" + target
		self.open(target, follow=True)

	def poll_live(self):
		if self.watching is False or self.runs is None:
			return False
		data = live.read(self.runs.name)
		current = data if self.watching or data.get("auto") is True else {}
		if current.get("ended"):
			companion.ingest(self.runs, current)
			current = {}
		if current == self.observed:
			# The entire end screen can pass between polls.
			if not current and getattr(self, "menu", None):
				last = self.runs.snapshot().get("ignored_session")
				if last != getattr(self, "last_finished", None):
					self.last_finished = last
					self.refresh_bookmarks()
					return True
			return False
		if current and current.get("session") and self.runs.snapshot().get("ignored_session")==current["session"]:
			current = {}
			if not self.observed:
				return False
		if current and self.observed and current.get("pid")==self.observed.get("pid"):
			before = companion.equipment(self.observed.get("equipped",[]))
			after = companion.equipment(current["equipped"])
			lost = [name for name in ("Magic resistance","Reflection") if name in before and name not in after]
			if lost:
				self.notify("Check gear · no visible source of " + ", ".join(lost))
		companion.ingest(self.runs,current)
		if current.get("session") != self.observed.get("session"):
			self.refresh_bookmarks()
		self.observed = current
		return True

	def panel(self, kind):
		if live.manual_only() and kind == "dashboard":
			kind = "tracker"
		self.load_runs()
		self.poll_live()
		data = tracker.panel(self.load_runs(), kind, self.observed, self.db, self.width)
		if kind == "live" and self.watching and not self.observed:
			data.lines[0] = "Waiting for this character’s companion file…"
		if kind == "bookmarks":
			self.saved = set(data.choices)
		elif kind == "tracker":
			self.saved = set(data.data["bookmarks"])
		view = View(data.title, data.lines, data.choices, kind)
		if self.menu and self.menu.kind == kind:
			view.focus = min(self.menu.focus, len(view.choices) - 1)
			view.parent = self.menu.parent
			view.top = self.menu.top
			view.page = min(self.menu.page, (len(view.lines) - 1) // self.page_size(view))
		self.menu = view

	@property
	def resetting(self):
		return self.menu is not None and self.menu.kind in ("reset","load-kit")

	def confirm_reset(self, answer):
		if self.menu.kind == "load-kit":
			if answer not in ("yes","no","back","b"):
				raise ValueError("Type yes to replace the checklist or no to cancel.")
			action = self.menu.target
			self.menu = self.menu.parent
			if answer == "yes":
				self.notify(kit.change(self.load_runs(), action))
				self.panel("kit")
			return
		if answer not in ("yes", "no", "back", "b"):
			raise ValueError("Type yes to reset this character or no to cancel.")
		name = self.menu.target
		if answer != "yes":
			self.menu = self.menu.parent
			self.notify("Reset canceled.")
			return
		self.notify(tracker.change(self.runs, "reset", name))
		self.watching, self.observed = False, {}
		self.saved.clear()
		self.menu = self.current = None
		self.past.clear()
		self.future.clear()
		self.panel("tracker")

	def track(self, command, term):
		runs = self.load_runs()
		if command == "live" and term in ("on","off"):
			if live.manual_only():
				self.notify("Manual mode. Restart with nhwiki --live -i dashboard to connect.")
				return
			self.watching, self.observed = term == "on", {}
			self.panel("live")
			return
		if command == "kit" and (term.lower() == "default" or term.lower().startswith("use ")) and "kit" in runs.snapshot():
			self.menu = View("Replace ascension kit?", [
				"Loading this plan replaces the current rows and clears all checks.",
				"Saved templates are unchanged. Type yes to load or no to cancel."
			], [], "load-kit", target=term, parent=self.menu)
			return
		if command == "kit" and term == "help":
			self.menu = View("Kit commands", kit.HELP.splitlines(), [], "kit-help", parent=self.menu)
			return
		if command == "kit" and term.startswith("open "):
			n = term.split()[1]
			row = tracker.item(kit.rows(runs.snapshot()), n, "kit row")
			if not self.menu or self.menu.kind != "kit":
				self.panel("kit")
			self.menu.focus = int(n)-1
			items = row["items"]
			self.menu = View(row["label"], [f"[{i}] {v}" for i,v in enumerate(items,1)], items,
				"kit-items", parent=self.menu)
			return
		if command == "reset":
			data = runs.snapshot()
			lines = [f"Clear all run data for {runs.name}?", "",
				f"This removes {len(data['bookmarks'])} bookmarks and {len(data['notes'])} notes.",
				"Clears kit, intrinsics and all companion records. Saved kits stay.",
				f"The new run will be named {term or runs.name}. Other characters stay saved.", "",
				"Type yes and press Enter to reset, or no to cancel."]
			self.menu = View("Confirm reset", lines, [], "reset", target=term, parent=self.menu)
		elif command == "bookmarks" and term:
			self.open(tracker.item(runs.snapshot()["bookmarks"], term, "bookmark"), follow=True)
		elif not term and command in ("tracker", *tracker.PANELS):
			self.panel(command)
		else:
			current = self.current.target if self.current else ""
			if command in companion.PAGES:
				self.poll_live()
			self.notify(tracker.change(runs, command, term, db=self.db, current=current, observed=self.observed))
			if command in companion.PAGES:
				self.panel(command)
				return
			if command == "kit":
				self.panel("kit")
				return
			if command in ("new", "character"):
				self.watching = None if self.watching is not False else False
				self.observed = {}
				self.poll_live()
			if command in ("new", "character", "bookmark", "unbookmark"):
				self.refresh_bookmarks()
			if command in ("new", "character"):
				self.menu = None
				if not self.current:
					self.panel("tracker")
			elif self.menu and self.menu.kind in ("tracker", *tracker.PANELS):
				self.panel(self.menu.kind)
			elif not self.current:
				self.panel("tracker")

	@property
	def finding(self):
		return self.current.find if self.current and not self.menu else None

	def find_input(self):
		view = self.article()
		first = view.page * self.page_size(view)
		return "\n".join(view.lines), sum(len(line) + 1 for line in view.lines[:first])

	def find(self, query):
		if self.menu:
			raise ValueError("Close the menu with Back to find text in the article.")
		text, start = self.find_input()
		if not query and self.finding:
			self.repeat(1)
			return
		self.current.find = Find.start(text, query, start)
		self.go_match()

	def clear_find(self):
		self.current.find = None

	def repeat(self, step):
		find = self.finding
		if not find:
			raise ValueError("Use /TEXT to find something first.")
		find.index = (find.index + step) % len(find.matches)
		find.pinned = True
		self.go_match()

	def go_match(self):
		view = self.current
		first, _ = self.finding.current
		row = "\n".join(view.lines).count("\n", 0, first)
		view.page = row // self.page_size(view)

	def page_size(self, view):
		# Keep a search hit and its one-line preview on the same screen.
		return self.height // 2 * 2 if view.kind == "results" else self.height

	def turn(self, step):
		view = self.menu or self.current
		if not view:
			raise ValueError("Type a title or search WORDS to get started.")
		if view.page + step < 0 or (view.page + step) * self.page_size(view) >= len(view.lines):
			raise ValueError("First screen." if step < 0 else "Last screen.")
		view.page += step

	def shortcuts(self, view, lines):
		"""Prefer targets named on this screen. Keep numbers stable across the article."""
		visible = " ".join(" ".join(lines).casefold().split())
		preview = f"Links ({len(view.choices)})"
		for i, name in enumerate(view.choices, 1):
			if name.partition("#")[0].casefold() not in visible:
				continue
			entry = f"  [{i}] {name}"
			if len(preview + entry) > self.width:
				break
			preview += entry
		return preview

	def show(self):
		view = self.menu or self.current
		if not view:
			print(plain_help())
			return
		size = self.page_size(view)
		start = size * view.page
		total = (len(view.lines) + size - 1) // size
		label = f"{view.title}  ·  {view.page + 1}/{total}"
		if view.kind == "article" and view.target in self.saved:
			label += "  ·  ★ saved"
		visible = view.lines[start:start + size]
		if view.find:
			label += "  ·  " + view.find.status
			offset = sum(len(line) + 1 for line in view.lines[:start])
			a, b = view.find.current
			for i, line in enumerate(visible):
				left, right = max(a - offset, 0), min(b - offset, len(line))
				if left < right:
					visible[i] = line[:left] + "⟦" + line[left:right] + "⟧" + line[right:]
				offset += len(line) + 1
		lines = ["", label, "─" * min(len(label), self.width), *visible]
		if view.kind == "article":
			if view.choices:
				lines.append(self.shortcuts(view, visible))
			hint = ("n/N matches · clear" if view.find else "/ find") + " · links · sections · back · ? help · q"
		elif self.resetting:
			hint = "yes confirm · no cancel · help · q"
		elif view.kind == "kit":
			hint = "number toggles · kit open N · kit help · back"
		elif view.kind == "intrinsics":
			hint = "type a number to toggle · back · help · q"
		else:
			hint = ("type a number to open · " if view.choices else "") + "back · help · q"
		lines.append(("Enter for more · " if view.page + 1 < total else "") + hint)
		print(render.clean("\n".join(lines)))

	def execute(self, line):
		command, _, term = line.strip().partition(" ")
		command, term = command.casefold(), term.strip()
		if command in ("quit", "q", "exit") and not term:
			return False
		if command in ("help", "?", "--help") and not term:
			self.help()
			return True
		if self.resetting:
			self.confirm_reset(line.strip().casefold())
		elif command in ("price", "prices") and prices.handles(term):
			lines = prices.lookup(term, self.width).splitlines()
			parent = self.menu.parent if self.menu and self.menu.kind == "price" else self.menu
			self.menu = View("Price lookup · NetHack 5.0.0", lines, [], "price", parent=parent)
		elif tracker.handles(command, term):
			self.track(command, term)
		elif line in ("n", "N") and self.finding:
			self.repeat(1 if line == "n" else -1)
		elif command == "clear" and not term:
			if self.finding:
				self.clear_find()
		elif command == "find":
			self.find(term)
		elif command in ("back", "b", "forward", "f") and not term:
			self.move(command in ("back", "b"))
		elif command in ("next", "n", "", "prev", "p") and not term:
			self.turn(-1 if command in ("prev", "p") else 1)
		elif command == "show" and not term:
			pass
		elif command in ("links", "l", "sections"):
			self.list_choices("links" if command == "l" else command, term)
		elif command == "section":
			if not term:
				raise ValueError("Type section NAME or sections for a list.")
			self.open(self.article().title + "#" + term)
		elif command in ("search", "titles"):
			self.search(command, term)
		elif line.startswith("/"):
			if self.current and self.current.kind == "article" and not self.menu:
				self.find(line[1:].strip())
			else:
				self.search("search", line[1:].strip())
		elif command.isdecimal() and not term:
			self.choose(command)
		elif command in ("follow", "link"):
			self.choose(term)
		elif command in ("open", "show"):
			if not term:
				raise ValueError("Type open followed by an article title.")
			self.open(term)
		else:
			self.open(line)
		self.show()
		return True


def initial_command(initial):
	commands = ("price ", "prices ", "search ", "titles ", "open ", "show ", "bookmarks ")
	if initial not in ("price", "prices", "help", "tracker", *tracker.PANELS) and not initial.startswith(commands):
		return "show " + initial
	return initial


def session(db, initial, limit, plain=False):
	if not plain and sys.stdin.isatty() and sys.stdout.isatty():
		try:
			from . import screen
		except ImportError:
			pass  # Some Python builds omit curses.
		else:
			if screen.available():
				return screen.run(db, initial, limit)
	if sys.stdin.isatty():
		try:
			import readline  # Enable line editing and command history where available.
		except ImportError:
			pass
	browser = Browser(db, limit)
	print("NetHackWiki · offline   |   search WORDS · open TITLE · tracker · back · help · q")
	while True:
		try:
			if initial:
				line, initial = initial_command(initial), ""
			else:
				line = input("nhwiki> ").strip()
			if not browser.execute(line):
				return 0
		except (ValueError, sqlite3.Error, OSError) as exc:
			print(render.clean(str(exc)))
		except (EOFError, KeyboardInterrupt):
			print()
			return 0
