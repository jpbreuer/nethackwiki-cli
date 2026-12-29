"""Recognize a bounded set of visible facts. Do not retain terminal lines."""
import re
from uuid import uuid4
from . import field

GAIN = {
	"You feel a momentary chill.": "Fire resistance",
	"You feel wide awake.": "Sleep resistance",
	"You feel full of hot air.": "Cold resistance",
	"You feel very firm.": "Disintegration resistance",
	"Your health currently feels amplified!": "Shock resistance",
	"You feel healthy.": "Poison resistance",
	"You feel especially healthy.": "Poison resistance",
	"You feel very jumpy.": "Teleportation",
	"You feel in control of yourself.": "Teleport control",
	"You feel a strange mental acuity.": "Telepathy",
}
LOSS = {
	"You feel warmer.": "Fire resistance",
	"You feel cooler.": "Cold resistance",
	"You feel less jumpy.": "Teleportation",
	"Your senses fail!": "Telepathy",
	"You feel a little sick!": "Poison resistance",
	"You feel paranoid.": "Invisibility",
	"You thought you saw something!": "See invisible",
	"You feel slower.": "Speed",
	"You feel clumsy.": "Stealth",
}
CONDUCT = {
	"gone without food": "Foodless",
	"followed a strict vegan diet": "Vegan",
	"been vegetarian": "Vegetarian",
	"been an atheist": "Atheist",
	"never hit with a wielded weapon": "Weaponless",
	"been a pacifist": "Pacifist",
	"been illiterate": "Illiterate",
	"never genocided any monsters": "Genocideless",
	"never polymorphed an object": "Polypileless",
	"never changed form": "Polyselfless",
	"used no wishes": "Wishless",
}
PATTERNS = field.ACTIONS + [
	("meal", r"You finish eating (?:the |an? |your )?([\w '-]{1,48}) corpse[.!]"),
	("broken", r"You begin praying to [^.!?]{1,45}[.!]", "Atheist"),
	("prayed", r"You finish your prayer[.!]"),
	("taste", r"This ([\w '-]{1,48}) corpse (?:tastes|is) "),
	("wiped", r"Wiped out (?:all |the )?([\w '-]{1,50})[.!]"),
	(
		"near",
		r"(?:The |A |An )([A-Za-z '-]{2,36}?) (?:hits|bites|stings|misses|claws|kicks|touches|engulfs) you[.!]",
	),
	("near", r"You (?:hit|miss|kill|destroy|smite) (?:the |an? )([A-Za-z '-]{2,36})[.!]"),
	("near", r"You see here (?:an? |the )?([\w +'-]{2,55})[.]"),
	("broken", r"You have hit with a wielded weapon [1-9]\d* times?", "Weaponless"),
	("broken", r"You have used [1-9]\d* wish", "Wishless"),
	("broken", r"You have genocided [1-9]\d* type", "Genocideless"),
	("broken", r"You have changed form [1-9]\d* time", "Polyselfless"),
	("broken", r"You have polymorphed [1-9]\d* item", "Polypileless"),
]
for kind, phrases in (("gain", GAIN), ("loss", LOSS), ("kept", CONDUCT)):
	for phrase, value in phrases.items():
		PATTERNS.append(
			(kind, re.escape("You have " + phrase if kind == "kept" else phrase), value)
		)


def turn(stats):
	match = re.search(r"\bT:\s*(\d{1,12})\b", " ".join(stats))
	return int(match[1]) if match else None


class Monitor:
	def __init__(self):
		self.restored = False
		self.started = False
		self.ended = False
		self.session = uuid4().hex
		self.seq = 0
		self.events = []
		self.previous = {}
		self.tick = None
		self.sightings = []
		self.bags = {}
		self.open_bag = None
		self.wish = False

	def scan(self, lines, stats, screen=None, area=None):
		now = turn(stats)
		if now is not None:
			self.tick = now
		# Status/inventory and map cells do not belong in the message stream.
		rows = []
		for row in lines:
			if row[1:21] in ("─" * 20, "q" * 20, "-" * 20):
				if rows:
					break
				continue
			line = row[1:81] if row.startswith(("│", "|", "x")) else row[:80]
			rows.append(line.strip(" │|"))
		text = " ".join(" ".join(rows).split())
		# A saved game has a distinct "welcome back" greeting. Never
		# treat a reconnect, a low HP reading or a life save as death.
		if "welcome back to NetHack" in text:
			self.restored = True
		if not self.restored and "welcome to NetHack!" in text and "You are " in text and now in (None, 1):
			self.started = True
		if ("Do you want to see what you had when you died?" in text
				or "Do you want to see what you had when you quit?" in text
				or ("Do you want your possessions identified?" in text
					and any(re.search(r"\bHP:\s*0\(", line) for line in stats))
				or any("hit points when you died." in line for line in lines)
				or (any("REST" in line for line in lines) and any("PEACE" in line for line in lines)
					and any("You died in " in line for line in lines))):
			self.ended = True
		# A centered #conduct dialog may extend into the inventory column.
		if any("Voluntary challenges:" in row for row in lines):
			text = " ".join(" ".join(lines).split())
		found = []
		branch = field.overview(lines)
		if branch:
			found.append((len(text), "branch", branch))
		view = field.container(lines)
		overlay = any(
			marker in text
			for marker in ("Do what with it?", "Voluntary challenges:", "Contents of ")
		)
		if screen is not None and stats and not branch and not overlay and not view:
			self.sightings = field.sightings(screen, area or field.map_area(lines))
		prompt = "For what do you wish?"
		if prompt in text:
			self.wish = True
		response = text.rpartition(prompt)[2]
		if self.wish and re.search(
			r"\b[a-zA-Z] - (?:an? |the |\d+ |blessed |uncursed |cursed )", response
		):
			found.append((len(text), "suspect", "Wishless"))
			self.wish = False
		elif self.wish and "For what do you wish?" not in text:
			self.wish = False
		if not view:
			for row in lines:
				empty = field.EMPTY.search(row)
				if empty:
					view = (empty[1].casefold(), [])
		if view and view != self.open_bag:
			name, items = view
			self.seq += 1
			self.bags.pop(name, None)
			self.bags[name] = [self.seq, self.tick, items]
			while len(self.bags) > 5:
				del self.bags[next(iter(self.bags))]
		self.open_bag = view
		for kind, pattern, *constant in PATTERNS:
			for m in re.finditer(pattern, text):
				value = constant[0] if constant else (m[1].strip() if m.lastindex else "Prayer")
				found.append((m.start(), kind, value))
		counts = {}
		for _, kind, value in sorted(found):
			key = (kind, value)
			counts[key] = counts.get(key, 0) + 1
			if counts[key] <= self.previous.get(key, 0):
				continue
			self.seq += 1
			self.events.append([self.seq, self.tick, kind, value])
		self.events = self.events[-80:]
		# A menu can cover the message window. Keep old matches until play resumes.
		if not stats or "Voluntary challenges:" in text:
			for key, count in self.previous.items():
				if key[0] not in ("kept", "broken"):
					counts.setdefault(key, count)
		self.previous = counts

	def payload(self):
		return dict(
			session=self.session, started=self.started, ended=self.ended,
			events=self.events.copy(),
			sightings=self.sightings,
			bags=self.bags.copy(),
		)
