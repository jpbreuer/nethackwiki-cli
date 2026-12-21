"""Shared navigation and the plain prompt for terminals without cursor control."""

import shutil
import sys
import textwrap
from dataclasses import dataclass

from . import render, store

HELP = """\
  search WORDS or /WORDS   Search article text
  titles TEXT              Find partial titles and aliases
  open TITLE or TITLE      Read an article, e.g. bag of holding
  links [TEXT]             List this article's links, optionally filtered
  NUMBER                   Open a numbered link, result or section
  sections                 List headings in this article
  section NAME             Jump to a heading
  next or Enter / prev     Page through the current text or list
  back or b / forward      Return to a previous view or revisit it
  show                     Redraw the current screen
  help / quit or q         Show these commands or end the session
Use open for names that match commands or numbers. No shell quotes needed."""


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

	def visit(self, view):
		# Menus are temporary. Following a link records the article underneath it.
		if self.current:
			self.past.append(self.current)
		self.current = view
		self.menu = None
		self.future.clear()

	def move(self, backward):
		if backward and self.menu:
			self.menu = None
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
		print(HELP)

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
		if spans and text != body:
			start = body.index(text)
			spans = [(a - start, b - start, t) for a, b, t in spans if start <= a < b <= start + len(text)]
		self.visit(View(title, self.article_lines(text), links, body=body, spans=tuple(spans)))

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
		if view.kind == "sections":
			target = self.current.title + "#" + target
		self.open(target, follow=True)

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
			print(HELP)
			return
		size = self.page_size(view)
		start = size * view.page
		total = (len(view.lines) + size - 1) // size
		label = f"{view.title}  ·  {view.page + 1}/{total}"
		visible = view.lines[start:start + size]
		lines = ["", label, "─" * min(len(label), self.width), *visible]
		if view.kind == "article":
			if view.choices:
				lines.append(self.shortcuts(view, visible))
			hint = "links · sections · back · help · q"
		else:
			hint = "type a number to open · back · help · q"
		lines.append(("Enter for more · " if view.page + 1 < total else "") + hint)
		print(render.clean("\n".join(lines)))

	def execute(self, line):
		command, _, term = line.strip().partition(" ")
		command, term = command.casefold(), term.strip()
		if command in ("quit", "q", "exit") and not term:
			return False
		if command in ("help", "?") and not term:
			self.help()
			return True
		if command in ("back", "b", "forward", "f") and not term:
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
	if not initial.startswith(("search ", "titles ", "open ", "show ")):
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
	print("NetHackWiki · offline   |   search WORDS · open TITLE · links · back · help · q")
	while True:
		try:
			if initial:
				line, initial = initial_command(initial), ""
			else:
				line = input("nhwiki> ").strip()
			if not browser.execute(line):
				return 0
		except ValueError as exc:
			print(render.clean(str(exc)))
		except (EOFError, KeyboardInterrupt):
			print()
			return 0
