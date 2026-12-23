"""Observe only recognized game regions. Never save map coordinates or terminal text."""
import re
from collections import Counter

BRANCHES = {
	"The Dungeons of Doom": "Dungeons",
	"The Gnomish Mines": "Mines",
	"Sokoban": "Sokoban",
	"The Quest": "Quest",
	"Gehennom": "Gehennom",
	"Vlad's Tower": "Vlad's Tower",
	"Fort Ludios": "Fort Ludios",
	"The Elemental Planes": "Planes",
	"The Endgame": "Endgame",
}
HEAD = re.compile("(" + "|".join(re.escape(v) for v in BRANCHES) + r")\s*:", re.I)
BAG = r"(?:bag of holding|oilskin sack|sack|bag|large box|chest|ice box|box|container|bag of tricks)(?: (?:named|called) [\w '-]{1,28})?"
QUAL = r"(?:(?:an?|the|your|blessed|cursed|uncursed|greased|empty|locked|unlocked) )*"
CONTENTS = re.compile(r"Contents of " + QUAL + "(" + BAG + r"):", re.I)
EMPTY = re.compile(r"(?:Your |The )" + QUAL + "(" + BAG + r") is (?:now )?empty\.", re.I)
GROUPS = {
	"Weapons",
	"Armor",
	"Tools",
	"Amulets",
	"Rings",
	"Food",
	"Comestibles",
	"Wands",
	"Spellbooks",
	"Potions",
	"Scrolls",
	"Gems",
	"Coins",
	"Gems/Stones",
	"Rocks",
	"Miscellaneous",
}
SYMBOLS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ@&;:'"
COLORS = {
	"brown": "brown",
	"yellow": "brown",
	"brightyellow": "yellow",
	"brightbrown": "yellow",
	"red": "red",
	"brightred": "orange",
	"white": "gray",
	"brightwhite": "white",
	"brightblack": "gray",
}
ACTIONS = [
	("suspect", r"You (?:kill|destroy) (?:the |an? )[\w '-]{1,42}[.!]", "Pacifist"),
	("suspect", r"You (?:hit|smite|slash|stab|bash) (?:the |an? )[\w '-]{1,42}[.!]", "Weaponless"),
	(
		"suspect",
		r"You (?:begin to read|read|memorize|write in the dust|engrave in the floor)\b",
		"Illiterate",
	),
	("suspect", r"You turn into (?:an? |the )[\w '-]{1,42}[.!]", "Polyselfless"),
	("suspect", r"You (?:offer|sacrifice) (?:an? |the |your )", "Atheist"),
	(
		"suspect",
		r"(?:You finish eating|This (?:apple|food ration|carrot|banana|pear) (?:is|tastes))\b",
		"Foodless",
	),
	(
		"suspect",
		r"You finish eating (?:the |an? |your )?(?:egg|pancake|cream pie|lump of royal jelly)\b",
		"Vegan",
	),
	(
		"suspect",
		r"You finish eating (?:the |an? |your )?(?!(?:lichen|[a-z]+ mold|shrieker|violet fungus|gelatinous cube|acid blob|[a-z]+ jelly|[a-z]+ pudding) corpse)[\w '-]{1,42} corpse[.!]",
		"Vegetarian",
	),
	(
		"suspect",
		r"You finish eating (?:the |an? |your )?(?:tripe ration|meatball|meat stick|huge chunk of meat|meat ring)\b",
		"Vegetarian",
	),
	("suspect", r"You (?:have been granted a wish|make a wish|wish for (?:an? |the ))", "Wishless"),
	("broken", r"You (?:broke|violated) (?:your )?wishless conduct", "Wishless"),
	("branch", r"You arrive at the Valley of the Dead", "Gehennom"),
	("branch", r"You enter what seems to be an older, more primitive world", "Dungeons"),
]
for title, name in BRANCHES.items():
	ACTIONS.append(
		(
			"branch",
			r"You (?:enter|arrive (?:in|at)|return to|are in) (?:the )?"
			+ re.escape(title.removeprefix("The "))
			+ r"\b",
			name,
		)
	)


def overview(lines):
	current = None
	for line in lines:
		for title, name in BRANCHES.items():
			if (
				"You are in " + title.removeprefix("The ") + ", on level " in line
				or "You are in the " + title.removeprefix("The ") + ", on level " in line
			):
				return name
		match = HEAD.search(line)
		if match:
			current = BRANCHES.get(next((k for k in BRANCHES if k.lower() == match[1].lower()), ""))
		if "You are here" in line and "Level " in line:
			return current
	return None


def container(lines):
	for y, row in enumerate(lines):
		m = CONTENTS.search(row)
		if not m:
			continue
		left = m.start()
		edge = re.search(r"[│|x]", row[m.end() :])
		right = m.end() + edge.start() if edge else len(row)
		items = []
		for line in lines[y + 1 :]:
			cell = line[left:right].strip()
			if cell.startswith(("───", "---", "qqq", "(end)", "(Page", "--More--")):
				break
			if not cell or cell in GROUPS:
				continue
			cell = re.sub(r"^(?:[a-zA-Z$#] *[-)+] +|\* +)", "", cell)
			if re.match(r"^(?:an?|the|some|blessed|cursed|uncursed|\d+|[+-]\d+) ", cell, re.I):
				items.append(cell[:100])
		if items:
			return m[1].casefold(), items[:52]
	return None


def map_area(lines):
	edges = [i for i, line in enumerate(lines) if line[1:81] in ("─" * 80, "q" * 80, "-" * 80)]
	for i in reversed(edges):
		if i + 22 in edges:
			return i + 1, 1
	# Unbordered curses/tty maps immediately precede the status lines.
	if not edges:
		for i, line in enumerate(lines):
			if i >= 21 and "St:" in line and "Dx:" in line and "Co:" in line:
				return i - 21, 0
	return None


def sightings(screen, area):
	if not area:
		return []
	top, left = area
	counts = Counter()
	# While a prompt owns the cursor there is no reliable way to distinguish
	# the player from other @ symbols. Wait for the next unobscured turn.
	cx,cy = screen.cursor.x, screen.cursor.y
	hero = (left <= cx < left+80 and top <= cy < top+21
		and screen.buffer[cy][cx].data == "@")
	for y in range(top, top + 21):
		row = screen.buffer[y]
		for x in range(left, left + 80):
			cell = row[x]
			if cell.data not in SYMBOLS or not cell.data:
				continue
			if cell.data == "@" and (not hero or (x,y)==(cx,cy)):
				continue
			fg = cell.fg
			if cell.bold and fg in ("red", "green", "blue", "magenta", "cyan", "white", "brown"):
				fg = "bright" + ("yellow" if fg == "brown" else fg)
			counts[cell.data, COLORS.get(fg, fg)] += 1
		# A solid line of letters is usually a menu or dialog covering the map.
		if re.search(r"[A-Za-z]{5}", "".join(row[k].data for k in range(left, left + 80))):
			return []
	return [[s, c, n] for (s, c), n in counts.most_common(48)]
