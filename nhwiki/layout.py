"""Wrap article text for a terminal while keeping each wiki link selectable."""

import unicodedata
from dataclasses import dataclass


def _cells(char):
	if char.isascii():
		return 1
	if unicodedata.category(char) in ("Mn", "Me", "Cf"):
		return 0
	return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def cell_width(text):
	"""Count terminal columns in one printable line."""
	return len(text) if text.isascii() else sum(map(_cells, text))


def _fit(text, start, width):
	if text.isascii():
		return min(start + width, len(text))
	end = start
	while end < len(text):
		width -= _cells(text[end])
		if width < 0:
			break
		end += 1
	return end


def clip(text, width):
	"""Return the longest prefix that fits in the given number of columns."""
	return text[:_fit(text, 0, width)] if width > 0 else ""


def _expand_tabs(text, spans):
	# Only build an offset map for articles with literal tabs, e.g. source code.
	offsets = [0]
	column = 0
	for char in text:
		size = 8 - column % 8 if char == "\t" else 1
		offsets.append(offsets[-1] + size)
		column = 0 if char == "\n" else column + size
	return text.expandtabs(), [(offsets[a], offsets[b], target) for a, b, target in spans]


def _wrap(line, width):
	"""Yield slices of a logical line. Preserve every space in maps and tables."""
	if not line:
		yield 0, 0
		return
	pre = line.startswith("    ")
	start = 0
	while start < len(line):
		# Even a two-column character in a one-column window must advance.
		end = max(start + 1, _fit(line, start, width))
		if not pre and end < len(line):
			space = line.rfind(" ", start + 1, end + 1)
			if space > start and line[start:space].strip():
				end = space
		yield start, end
		start = end
		if not pre:
			while start < len(line) and line[start] == " ":
				start += 1


@dataclass
class Link:
	target: str
	# Each part is (row, start, end), using Python string indices on that row.
	parts: list[tuple[int, int, int]]


class Layout:
	"""Map source spans to wrapped rows without guessing targets from labels."""

	def __init__(self, text: str, spans: list[tuple[int, int, str]], width: int):
		if "\t" in text:
			text, spans = _expand_tabs(text, spans)
		self.lines = []
		self.links = []
		ranges = []
		offset = 0
		for line in text.split("\n"):
			for start, end in _wrap(line, max(1, width)):
				self.lines.append(line[start:end])
				ranges.append((offset + start, offset + end))
			offset += len(line) + 1

		# Both collections follow reading order. A link crossing a line break
		# still takes a single keypress to move past.
		row = 0
		for start, end, target in spans:
			while row < len(ranges) and ranges[row][1] <= start:
				row += 1
			parts = []
			i = row
			while i < len(ranges) and ranges[i][0] < end:
				left, right = ranges[i]
				a, b = max(start, left), min(end, right)
				if a < b:
					parts.append((i, a - left, b - left))
				i += 1
			if parts:
				self.links.append(Link(target, parts))
