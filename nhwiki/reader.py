"""Keyboard navigation for the terminal reader, independent of terminal I/O."""

import zlib

from . import render, store
from .interactive import Browser
from .layout import Layout


def menu_text(view):
	"""Each numbered result is one stop, including results with a second line."""
	spans = []
	offset = 0
	for line in view.lines:
		if len(spans) < len(view.choices) and line.startswith(f"[{len(spans)+1}] "):
			spans.append((offset, offset + len(line), view.choices[len(spans)]))
		offset += len(line) + 1
	return "\n".join(view.lines), spans


class Reader(Browser):
	def __init__(self, db, limit):
		super().__init__(db, limit)
		self.symbols = store.symbols(db)
		self.layout = None
		self.displayed = None
		self.message = ""
		self.help_open = False

	@property
	def view(self):
		return self.menu or self.current

	def help(self):
		self.help_open = True

	def notify(self, message):
		self.message = render.clean(message).split("\n")[0]

	def article_text(self, row, body):
		# Reread local markup to distinguish repeated labels and piped wiki links.
		format_page = render.inline_source if row["namespace"] == 100 else render.inline
		return format_page(zlib.decompress(row["source"]).decode(), self.symbols)

	def article_lines(self, text):
		# Layout wraps this later, carrying the link positions across line breaks.
		return text.split("\n") if text else ["No readable text in this article."]

	def resize(self, width, height):
		if (width, height) != (self.width, self.height):
			self.width, self.height = width, height
			self.displayed = None
			if self.menu and self.menu.kind=="dashboard":
				self.panel("dashboard")
			self.show()

	def show(self):
		view = self.view
		if view is None or view is self.displayed:
			return
		if view.kind == "article":
			text, spans = "\n".join(view.lines), view.spans
		else:
			text, spans = menu_text(view)
		self.layout = Layout(text, spans, self.width)
		self.displayed = view
		view.top = min(view.top, self.last_top)
		if view.find and view.find.pinned:
			self.go_match()
		elif 0 <= view.focus < len(self.layout.links):
			self.reveal(view.focus)
		else:
			self.select_visible()

	@property
	def last_top(self):
		return max(0, len(self.layout.lines) - self.height)

	@property
	def selected(self):
		if self.view and self.view.focus >= 0:
			return self.layout.links[self.view.focus]
		return None

	def select_visible(self):
		view = self.view
		view.focus = next((i for i, link in enumerate(self.layout.links)
			if link.parts[-1][0] >= view.top and link.parts[0][0] < view.top + self.height), -1)

	def reveal(self, index):
		view = self.view
		view.focus = index
		parts = self.selected.parts
		first, last = parts[0][0], parts[-1][0]
		if first < view.top or last >= view.top + self.height:
			# Keep context around the destination, including a wrapped label.
			view.top = min(self.last_top, max(0, first - self.height // 3, last - self.height + 1))

	def find_input(self):
		self.article()
		return self.layout.text, self.layout.ranges[self.view.top][0]

	def clear_find(self):
		super().clear_find()
		if not self.selected:
			self.select_visible()

	def go_match(self):
		"""Keep the whole match in sight and focus a link under it, if present."""
		view = self.view
		parts = self.layout.parts(*view.find.current)
		first, last = parts[0][0], parts[-1][0]
		if first < view.top or last >= view.top + self.height:
			view.top = min(self.last_top, max(0, first - self.height // 3, last - self.height + 1))
			view.top = min(first, view.top)
		start = parts[0][:2]
		end = (last, parts[-1][2])
		view.focus = -1
		for i, link in enumerate(self.layout.links):
			if link.parts[0][:2] >= end:
				break
			row, _, right = link.parts[-1]
			if (row, right) > start:
				view.focus = i
				break

	def step(self, direction):
		"""Visit each link once in reading order, scrolling past unlinked text."""
		view = self.view
		if not view:
			return
		from_match = view.find and view.find.pinned
		if view.find:
			view.find.pinned = False
		if view.focus >= 0:
			index = view.focus + direction
		elif from_match:
			# A match in plain text can sit between links on the same row.
			start = self.layout.parts(*view.find.current)[0][:2]
			index = next((i for i, link in enumerate(self.layout.links)
				if link.parts[0][:2] >= start), len(self.layout.links))
			if direction < 0:
				index -= 1
		elif direction > 0:
			index = next((i for i, link in enumerate(self.layout.links)
				if link.parts[0][0] >= view.top), len(self.layout.links))
		else:
			index = next((i for i in reversed(range(len(self.layout.links)))
				if self.layout.links[i].parts[-1][0] < view.top), -1)
		if 0 <= index < len(self.layout.links):
			self.reveal(index)
		else:
			view.top = max(0, min(self.last_top, view.top + direction))
			if self.selected:
				parts = self.selected.parts
				if parts[-1][0] < view.top or parts[0][0] >= view.top + self.height:
					view.focus = -1

	def scroll(self, top):
		if self.view:
			if self.view.find:
				self.view.find.pinned = False
			self.view.top = max(0, min(self.last_top, top))
			self.select_visible()

	def turn(self, step):
		if self.view:
			self.scroll(self.view.top + step * self.height)

	def follow(self):
		if not self.selected:
			self.turn(1)
			return
		if self.view.kind == "article":
			target = self.selected.target
			if target.startswith("#"):
				target = self.view.title + target
			self.open(target, follow=True)
		else:
			self.choose(str(self.view.focus + 1))
		self.show()
