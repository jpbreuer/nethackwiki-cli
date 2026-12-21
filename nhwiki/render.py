"""Convert the common NetHackWiki markup to readable, searchable text."""

import html
import re
import textwrap

from . import templates

HEADING = re.compile(r"^(#{2,6}) (.+)$", re.M)
BLOCK = re.compile(r"<(replacecharsblock|pre|nowiki)\b[^>]*>(.*?)</\1>", re.I | re.S)
LINK = re.compile(r"\[\[([^\[\]\n]+)\]\]")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
TAGS = re.compile(
	r"</?(?:span|div|font|center|strong|b|i|u|s|small|big|tt|code|var|sub|sup|onlyinclude|"
	r"includeonly|noinclude|section|poem|blockquote|ul|ol|dl|dd|dt|p|em|strike|del|ins|"
	r"references|nowiki|simpletabs|gallery|syntaxhighlight)\b[^>]*>", re.I)


def clean(text):
	return CONTROL.sub("", text)


def _math(match):
	value = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", match[1])
	return value.replace(r"\times", "×").replace(r"\cdot", "·")


def _cell(value):
	# Discard attributes before a cell's single pipe, preserving literal pipes.
	value = re.sub(r"^\s*(?:style|class|align|valign|width|colspan|rowspan|bgcolor|scope|data-sort-value)\s*=[^|]*\|", "", value, flags=re.I)
	return " ".join(value.split())


def _table(text):
	"""Retain row boundaries even when several cells appear on a single line."""
	rows, row, caption = [], [], ""
	for line in text.splitlines() + ["|-"]:
		line = line.strip()
		if not line:
			continue
		if line.startswith("|-"):
			if row:
				rows.append(row)
				row = []
		elif line.startswith("|+"):
			caption = _cell(line[2:])
		elif line[0] in "!|":
			row.extend(_cell(v) for v in re.split(r"\|\||!!", line[1:]))
		elif row:
			row[-1] += " " + line
		else:
			row.append(line)
	widths = {}
	for row in rows:
		for i, cell in enumerate(row):
			widths[i] = min(36, max(widths.get(i, 0), len(cell)))
	lines = [caption] if caption else []
	for row in rows:
		lines.append("    " + " | ".join(v.ljust(widths[i]) for i, v in enumerate(row)).rstrip())
	return lines


def _lines(text):
	table = None
	for line in text.splitlines():
		line = line.rstrip()
		if line.lstrip().startswith("{|"):
			table = [] if table is None else table
		elif table is not None:
			if line.strip().startswith("|}"):
				yield from _table("\n".join(table))
				table = None
			else:
				table.append(line)
		elif line.startswith((" ", "\t")):
			yield "    " + line[1:]
		elif not line:
			yield ""
		elif heading := re.fullmatch(r"(={2,6})\s*(.+?)\s*\1", line):
			yield ""
			yield "#" * len(heading[1]) + " " + heading[2].strip()
		elif item := re.match(r"^([*#:;]+)\s*(.+)", line):
			mark = {"*": "• ", "#": "• ", ":": "  ", ";": ""}[item[1][-1]]
			yield "  " * (len(item[1]) - 1) + mark + item[2]
		else:
			yield line
	if table:
		yield from _table("\n".join(table))


def render(raw, symbols=None):
	"""Return text with Markdown headings, plus internal links in reading order."""
	blocks, links = [], {}

	def protect(match):
		tag, value = match[1].lower(), match[2]
		if tag == "replacecharsblock":
			# The first paragraph defines tile colors. The remainder is the map.
			parts = re.split(r"\n[ \t]*\n", value.strip("\n"), maxsplit=1)
			value = html.unescape(parts[-1])
		if tag != "nowiki":
			value = "\n" + textwrap.indent(value.strip("\n"), "    ") + "\n"
		blocks.append(value)
		return f"\x00{len(blocks) - 1}\x00"

	def link(match):
		target, _, label = match[1].partition("|")
		target = target.strip().lstrip(":").replace("_", " ")
		if target.partition(":")[0].lower() in ("category", "file", "image", "media") and ":" in target:
			return ""
		if target and not target.startswith("#") and ":" not in target:
			links.setdefault(target.casefold(), target)
		return label.strip() or target

	text = re.sub(r"<!--.*?-->", "", clean(raw), flags=re.S)
	text = BLOCK.sub(protect, text)
	text = re.sub(r"<ref\b[^>]*?/\s*>|<ref\b[^>]*>.*?</ref\s*>", "", text, flags=re.I | re.S)
	text = re.sub(r"<gallery\b[^>]*>.*?</gallery>", "", text, flags=re.I | re.S)
	text = re.sub(r"<math\b[^>]*>(.*?)</math>", _math, text, flags=re.I | re.S)
	text = re.sub(r"(?m)^\|-\|[ \t]*$", "", text)
	text = templates.expand(text, symbols)
	for _ in range(4):
		text, n = LINK.subn(link, text)
		if not n or "[[" not in text:
			break
	text = re.sub(r"\[https?://[^\s\]]+(?:[ \t]+([^\]\n]*))?\]", r"\1", text)
	text = re.sub(r"'{2,5}|__(?:NOTOC|TOC|FORCETOC|NOEDITSECTION)__", "", text)
	text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
	text = re.sub(r"</li>\s*<li>", ", ", text, flags=re.I)
	text = re.sub(r"</?li>", "", TAGS.sub("", text), flags=re.I)
	text = html.unescape(text).replace("\xa0", " ")
	text = "\n".join(_lines(text))
	text = re.sub("\x00([0-9]+)\x00", lambda m: blocks[int(m[1])], text)
	text = re.sub(r"(?mi)^## References[ \t]*\n*(?=^## |\Z)", "", text)
	return clean(re.sub(r"\n{3,}", "\n\n", text)).strip("\n"), list(links.values())


def sections(text):
	return [(len(m[1]), m[2]) for m in HEADING.finditer(text)]


def select(text, section):
	"""An empty section selects the introduction. Include nested headings."""
	headings = list(HEADING.finditer(text))
	if not section:
		return text[:headings[0].start()].rstrip() if headings else text
	for i, match in enumerate(headings):
		if match[2].casefold() == section.casefold():
			end = next((m.start() for m in headings[i + 1:] if len(m[1]) <= len(match[1])), len(text))
			return text[match.start():end].rstrip()
	raise ValueError(f"No section named '{section}'. Try --sections for a list.")


def wrap(text, width):
	lines = []
	for line in text.splitlines():
		if line.startswith("    ") or len(line) <= width:
			lines.append(line)
		else:
			bullet = re.match(r"^ *• ", line)
			indent = " " * bullet.end() if bullet else ""
			lines.append(textwrap.fill(line, width, subsequent_indent=indent, break_on_hyphens=False))
	return "\n".join(lines)
