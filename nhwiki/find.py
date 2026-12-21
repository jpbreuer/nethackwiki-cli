"""Literal article searches. Keep offsets in the text, independent of screen width."""

import re
from bisect import bisect_left
from dataclasses import dataclass


@dataclass
class Find:
	query: str
	matches: list[tuple[int, int]]
	index: int
	pinned: bool = True

	@classmethod
	def start(cls, text, query, first):
		query = query.strip()
		if not query:
			raise ValueError("Type / followed by text to find in this article.")
		pattern = r"\s+".join(re.escape(word) for word in query.split())
		matches = [m.span() for m in re.finditer(pattern, text, re.IGNORECASE)]
		if not matches:
			raise ValueError(f"No matches for “{query}” in this article.")
		index = bisect_left(matches, (first,)) % len(matches)
		return cls(query, matches, index)

	@property
	def current(self):
		return self.matches[self.index]

	@property
	def status(self):
		return f"Match {self.index + 1} of {len(self.matches)}  ·  {self.query}"

	def visible(self, start, end):
		"""Include a phrase that began on the row above the viewport."""
		i = max(0, bisect_left(self.matches, (start,)) - 1)
		while i < len(self.matches) and self.matches[i][0] < end:
			a, b = self.matches[i]
			if b > start:
				yield i, a, b
			i += 1
