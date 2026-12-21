"""Turn common NetHackWiki templates into readable text and wiki links."""

import re


def collect_symbol(symbols: dict, title: str, body: str) -> None:
	"""Read monster glyphs and class names from the same dump as the articles."""
	title = title.casefold()
	if title == "template:monclasslink":
		for key, page in re.findall(r"^\|(.)=([^\n|{}]+)$", body, re.M):
			symbols["class:" + key] = page.strip()
	if not title.startswith("template:monsym/"):
		return
	name = title.split("/", 1)[1]
	glyph = re.match(r"\s*\{\{\w+\|(.|&nbsp;|<u>.</u>)\}\}", body)
	if glyph:
		value = glyph[1].replace("<u>", "").replace("</u>", "")
		symbols[name] = "blank" if value == "&nbsp;" else value
	redirect = re.match(r"\s*#redirect\s*\[\[template:monsym/([^\]]+)", body, re.I)
	if redirect:
		symbols.setdefault(name, "alias:" + redirect[1].casefold())


def _monster(name, args, options, symbols):
	first = args[0].replace("_", " ")
	target = first + (" (" + options["variant"] + ")" if options.get("variant") else "")
	glyph = symbols.get(target.casefold(), "")
	if not glyph:
		forms = [symbols.get(target.casefold() + suffix) for suffix in (" (human)", " (animal)")]
		if all(forms):
			glyph = "/".join(forms)
	if glyph.startswith("alias:"):
		target = glyph[6:]
		glyph = symbols.get(target, "")
		if glyph.startswith("alias:"):
			glyph = ""
	if name == "monsym":
		return glyph or first
	mode = args[1] if len(args) > 1 else ""
	label = glyph if glyph and (name == "msl" or mode == "only") else first
	link = _link(target, label)
	if not glyph or name != "monsymlink" or mode in ("only", "none"):
		return link
	return f"{link} {glyph}" if mode == "after" else f"{glyph} {link}"


_BOXES = {
	"monster", "potion", "wand", "scroll", "ring", "spellbook", "amulet", "armor",
	"weapon", "tool", "artifact", "artifact weapon", "comestible", "trap", "level",
}

# Group short fields, but give long lists (attacks and resistances) their own lines.
_STATS = (
	("level", "speed", "ac", "mr", "difficulty", "experience"),
	("size", "align", "genocidable", "frequency"),
	("base", "appearance", "slot", "type", "skill", "skillraw"),
	("cost", "weight", "material", "nutrition", "nutr", "conduct"),
	("smalldmg", "largedmg", "tohit", "bonusversus"),
	("maxcharges", "ink", "turns", "direction", "abundance", "equiv"),
	("branch", "from", "to", "bones", "teleport", "digfloor", "digwalls", "mapping"),
	("attacks",), ("resistances",), ("resistances conveyed",), ("special",),
	("affiliation",), ("whenwielded",), ("whencarried",), ("wheninvoked",),
	("whenused",), ("generation",), ("effect",),
)
_LABEL = {
	"ac": "AC", "mr": "MR", "align": "Alignment", "nutr": "Nutrition",
	"cost": "Base price", "smalldmg": "Damage vs. small", "largedmg": "vs. large",
	"tohit": "To hit", "skillraw": "Skill", "bonusversus": "Bonus against",
	"maxcharges": "Max charges", "equiv": "Equivalent", "digfloor": "Dig floor",
	"digwalls": "Dig walls", "base": "Base item", "whenwielded": "When wielded",
	"whencarried": "When carried", "wheninvoked": "When invoked", "whenused": "When used",
}


def _stats(options):
	rows = []
	for group in _STATS:
		row = []
		for key in group:
			value = options.get(key)
			if not value:
				continue
			if key == "cost" and value.isdecimal():
				value += " zm"
			value = re.sub(r"</li>\s*<li>", ", ", value, flags=re.I)
			value = re.sub(r"</?(?:ul|li)>", "", value, flags=re.I)
			label = _LABEL.get(key, key.capitalize())
			row.append(label + (" — " if len(group) == 1 else " ") + value)
		if row:
			rows.append("  ·  ".join(row))
	return "\n".join(rows) + "\n" if rows else ""


_SKIP = {
	"refsrc", "reffunc", "wikipedia", "attributes", "todo", "stub", "se-stub",
	"anchor", "languages", "featured", "noversion", "clear", "tocright", "patch",
	"variantinfo", "bilious", "disambig", "note", "lightradius", "tl", "tlx",
}
_PREFIX = {"+": "spellbook", "spell": "spellbook", "?": "scroll", "!": "potion",
	"/": "wand", "=": "ring", '"': "amulet"}


def _link(target, label=None):
	if "[[" in target:
		return target
	if label and target != label:
		return f"[[{target}|{label}]]"
	return f"[[{target}]]"


def _items(base, args, options):
	base = _PREFIX.get(base, base)
	if len(base) > 80 or "[[" in base:
		return ", ".join(args)
	items = [item if "[[" in item else _link(f"{base} of {item}", item) for item in args if item]
	conjunction = "or" if options.get("or") else "and" if options.get("and") else ""
	if conjunction and len(items) > 1:
		last = items.pop()
		return ", ".join(items) + ("," if len(items) > 1 else "") + f" {conjunction} {last}"
	return ", ".join(items)


def _number(name, args, options):
	if name in ("frac", "sfrac"):
		if len(args) == 1:
			return "1/" + args[0]
		return (" ".join(args[:-2]) + " " if len(args) > 2 else "") + "/".join(args[-2:])
	# Do not evaluate wiki expressions or convert unbounded digit strings.
	if any(len(value) > 16 for value in args + [options.get("bonus", "")]):
		return name + "(" + ", ".join(args) + ")"
	try:
		if name == "rn1" and len(args) >= 2:
			separator = args[2] if len(args) > 2 else "–"
			if separator.isalpha():
				separator = f" {separator} "
			return args[1] + separator + str(int(args[0]) + int(args[1]) - 1)
		if name == "davg" and len(args) % 2 == 0:
			total = 2 * int(options.get("bonus", "0"))
			for count, sides in zip(args[::2], args[1::2]):
				total += int(count) * (int(sides) + 1)
			return f"{total / 2:g}"
	except (ValueError, OverflowError):
		pass
	return name + "(" + ", ".join(args) + ")"


def _render(fields, symbols):
	name = fields[0].strip().replace("_", " ").casefold()
	if name in _SKIP or name.startswith(("nethack-", "variant-", "slashem-", "#", "fullurl:")):
		return ""
	args = []
	options = {}
	for field in fields[1:]:
		key, sep, value = field.partition("=")
		key = key.strip().casefold()
		if sep and re.fullmatch(r"[\w -]+", key):
			if key.isdecimal() and len(key) <= 2 and int(key):
				index = int(key)
				args.extend([""] * (index - len(args)))
				args[index - 1] = value.strip()
			else:
				options[key] = value.strip()
		else:
			args.append(field.strip())
	first = args[0] if args else ""
	second = args[1] if len(args) > 1 else ""
	if name in _BOXES and options:
		return _stats(options)
	if name in ("frac", "sfrac", "davg", "rn1"):
		return _number(name, args, options)
	if name in ("no", "yes", "partial"):
		return first or name.capitalize()
	if name in ("kbd", "kbdsym"):
		return "+".join(args)
	if name == "!":
		return "&#124;"
	if name == "random appearance":
		return "random"
	if name == "of":
		return _items(first, args[1:], options)
	if name.endswith(" of"):
		return _items(name[:-3], args, options)
	if name in ("monsym", "msl", "monsymlink", "monlink") and first:
		return _monster(name, args, options, symbols)
	if name in ("mcsl", "monclass", "monclasslink", "monclassname"):
		page = symbols.get("class:" + (first or " "))
		if not page:
			return first
		if name == "monclassname":
			return page
		return (first + " " if name == "monclass" else "") + _link(page, first if name == "mcsl" else None)
	if name in ("questmon", "varquestmon") and len(args) >= 3:
		return f"{first} — [[{second}]] [[quest {args[2]}]]."
	if name == "main":
		links = [_link(a, options.get(f"l{i}")) for i, a in enumerate(args, 1) if a]
		return "See " + ", ".join(links)
	if name in ("otheruses", "for"):
		other = args[1:] if name == "otheruses" else args
		if len(other) < 2:
			return ""
		subject = f"This article covers {first}. " if name == "otheruses" and first else ""
		return subject + "For " + (other[0] or "other uses") + ", see " + ", ".join(map(_link, other[1:])) + "."
	if name == "distinguish":
		return "Distinct from " + ", ".join(map(_link, args)) + "."
	if name in ("sa", "aa", "va"):
		return second or first
	if name == "message":
		return f"“{first}”" + (" — " + second if second else "")
	if name in ("upcoming", "recent"):
		return f"Version note ({first}) — {second}"
	if name == "commit":
		return second or "commit " + first[:8]
	if name == "encyclopedia":
		return "\n".join(filter(None, (options.get("quote", first), options.get("author", second))))
	if name == "encyclopedia-redirect":
		return "See " + _link(first)
	# Color wrappers, quotations and unfamiliar formatting templates.
	return " ".join(filter(None, args))


_TOKEN = re.compile(r"\{\{|\}\}|\[\[|\]\]|\||</?(?:nowiki|replacecharsblock)>", re.I)


def expand(text: str, symbols=None) -> str:
	"""Expand inner templates first. Pipes inside links or literal blocks are data."""
	if "{{" not in text:
		return text
	stack = []
	parts = []
	fields = []
	links = start = 0
	literal = ""
	for match in _TOKEN.finditer(text):
		token = match[0]
		if literal:
			if token.lower() == literal:
				literal = ""
			continue
		if token.startswith("<"):
			if not token.startswith("</"):
				literal = "</" + token[1:].lower()
			continue
		if token == "[[":
			links += 1
		elif token == "]]":
			links = max(0, links - 1)
		elif token == "{{":
			if len(stack) >= 32:
				return text
			parts.append(text[start:match.start()])
			stack.append((parts, fields, links))
			parts, fields, links = [], [], 0
			start = match.end()
		elif stack and (token == "}}" or (token == "|" and not links)):
			parts.append(text[start:match.start()])
			fields.append("".join(parts))
			parts = []
			if token == "}}":
				value = _render(fields, symbols or {})
				parts, fields, links = stack.pop()
				parts.append(value)
			start = match.end()
	parts.append(text[start:])
	# Some pages omit a closing brace. Keep their remaining text and any
	# successfully expanded templates further down the same page.
	while stack:
		fields.append("".join(parts))
		value = "{{" + "|".join(fields)
		parts, fields, links = stack.pop()
		parts.append(value)
	return "".join(parts)
