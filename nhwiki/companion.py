"""Per-character companion panels. Keep observations separate from manual checks."""
import re
from . import events, innate, kit, dashboard
from .runs import TRAITS

PAGES = ("meals", "abilities", "gear", "prayers", "dungeon", "genocides", "conducts", "nearby", "dashboard", "monsters", "bags")
LABELS = (
	"Meals and effects",
	"Next abilities",
	"Equipment risks",
	"Prayer timer",
	"Dungeon notebook",
	"Genocides",
	"Conducts",
	"Nearby articles",
	"Live dashboard",
	"Monster candidates",
	"Container memory",
)
SOURCES = {
	"Magic resistance": [
		"cloak of magic resistance",
		"gray dragon scale mail",
		"gray dragon scales",
	],
	"Reflection": [
		"amulet of reflection",
		"shield of reflection",
		"silver dragon scale mail",
		"silver dragon scales",
	],
	"Speed": ["speed boots"],
	"Levitation": ["levitation boots"],
	"Water walking": ["water walking boots"],
	"Stealth": ["elven boots"],
	"Displacement": ["cloak of displacement"],
	"Invisibility": ["cloak of invisibility"],
	"Jumping": ["jumping boots"],
	"Flying": ["amulet of flying"],
	"Magical breathing": ["amulet of magical breathing"],
	"Telepathy": ["helm of telepathy", "amulet of ESP"],
}
for color, trait in (
	("red", "Fire"),
	("orange", "Sleep"),
	("blue", "Shock"),
	("white", "Cold"),
	("green", "Poison"),
	("black", "Disintegration"),
	("yellow", "Acid"),
):
	SOURCES[trait + " resistance"] = [color + " dragon scales", color + " dragon scale mail"]


def equipment(worn):
	result = {}
	for raw in worn:
		for name in TRAITS:
			if any(
				kit.matches(item, [raw]) for item in SOURCES.get(name, []) + ["ring of " + name]
			):
				result.setdefault(name, []).append(raw)
	return result


def level(state, data):
	stats = " ".join(state.get("stats", []))
	m = re.search(r"\b(Dlvl|Mines|Sokoban|Home|Tutorial)[: ]+(-?\d+)\b", stats)
	if not m:
		return ""
	return (data.get("branch") or data.get("detected_branch") or "Dlvl" if m[1] == "Dlvl" else m[1]) + " " + m[2]


def species(name):
	word = name.casefold().strip()
	if word.endswith("liches"):
		return word[:-2]
	if word.endswith("ies"):
		return word[:-3] + "y"
	return word if word.endswith("ss") else word.removesuffix("s")


def record(data, tick, kind, value):
	if kind=="branch":
		data["detected_branch"] = value
	if kind=="suspect":
		diet = ["Foodless","Vegan","Vegetarian"]
		names = diet[:diet.index(value)+1] if value in diet else [value]
		for name in names:
			conducts = data.setdefault("conducts",{})
			if conducts.get(name,[""])[0]!="broken":
				conducts[name]=["check",tick]
	if kind in ("taste", "meal", "gain", "loss"):
		history = data.setdefault("meals", [])
		history.append([tick, kind, value])
		if kind in ("gain", "loss"):
			data.setdefault("effects", {})[value] = kind
	if kind == "prayed" and tick is not None:
		data["prayer"] = tick
		data.setdefault("prayers", []).append(tick)
	if kind == "wiped":
		seen = data.setdefault("genocides", [])
		if species(value) not in [species(v) for v in seen]:
			seen.append(value)
	if kind in ("kept", "broken"):
		diet = ["Foodless", "Vegan", "Vegetarian"]
		if value in diet:
			i = diet.index(value)
			names = diet[i:] if kind == "kept" else diet[: i + 1]
		else:
			names = [value]
		for name in names:
			data.setdefault("conducts", {})[name] = [kind, tick]
	if kind in ("prayed", "wiped", "meal", "taste"):
		name = dict(prayed="Atheist", wiped="Genocideless", meal="Foodless", taste="Foodless")[kind]
		data.setdefault("conducts", {})[name] = ["broken", tick]


def ingest(runs, state):
	session = state.get("session")
	if session and state.get("started") and not state.get("ended"):
		before = runs.snapshot()
		if before.get("live_session") != session and before.get("ignored_session") != session:
			runs.live_boundary(session, False)
	if session and state.get("ended"):
		if runs.snapshot().get("ignored_session") != session:
			ingest(runs, dict(state, ended=False, started=False))
			runs.live_boundary(session, True)
		return
	batch = state.get("events", [])
	bags = state.get("bags",{})
	end = max([batch[-1][0] if batch else 0, *[bag[0] for bag in bags.values()]])
	if not end or not state.get("session"):
		return

	def cursor(data):
		session, seq = data.get("cursor", ["", 0])
		return seq if session == state["session"] else 0

	snapshot = runs.snapshot()
	if state["session"] == snapshot.get("ignored_session") or cursor(snapshot) >= end:
		return
	with runs._edit() as data:
		if data.get("ignored_session") == session:
			return
		last = cursor(data)
		for seq, tick, kind, value in batch:
			if seq > last:
				record(data, tick, kind, value)
		for name,(seq,tick,items) in bags.items():
			if seq>last:
				data.setdefault("bags",{})[name]=[tick,items]
		data["cursor"] = [state["session"], end]


def change(runs, command, term, state):
	action, _, arg = term.strip().partition(" ")
	arg = arg.strip()
	if not term.isprintable() or len(term) > 500:
		raise ValueError("Use one line of up to 500 characters.")
	with runs._edit() as data:
		if command=="bags" and action=="forget" and arg:
			if data.setdefault("bags",{}).pop(arg.casefold(),None) is None:
				raise ValueError("Use bags forget followed by the displayed container name.")
		elif command == "dungeon":
			book = data.setdefault("dungeon", [])
			if action == "branch" and arg:
				data["branch"] = "" if arg == "clear" else arg
			elif action == "delete" and arg.isdecimal() and 1 <= int(arg) <= len(book):
				book.pop(int(arg) - 1)
			elif action == "add" and arg:
				place, sep, note = arg.partition("|")
				if not sep:
					place, note = level(state, data), arg
				if not place.strip() or not note.strip():
					raise ValueError("Use dungeon add Mines 4 | stash by stairs")
				book.append([place.strip(), note.strip()])
			else:
				raise ValueError("Try dungeon add Mines 4 | stash or dungeon delete N")
		elif command == "genocides" and arg and action in ("add", "plan", "remove"):
			if action == "plan" and any(
				species(v) == species(arg) for v in data.get("genocides", [])
			):
				raise ValueError(
					"Already recorded as wiped out. Use genocides remove NAME to correct it."
				)
			for key in ("genocides", "targets"):
				data[key] = [v for v in data.get(key, []) if species(v) != species(arg)]
			if action == "add":
				record(data, None, "wiped", arg)
			elif action == "plan":
				data["targets"].append(arg)
		elif command == "conducts" and action in ("kept", "broken", "clear"):
			name = next(
				(v for v in events.CONDUCT.values() if v.casefold() == arg.casefold()), None
			)
			if not name:
				raise ValueError("Choose a conduct from the conducts panel.")
			if action == "clear":
				data.setdefault("conducts", {}).pop(name, None)
			else:
				record(data, events.turn(state.get("stats", [])), action, name)
		elif (
			command == "meals"
			and action == "clear"
			and arg.casefold() in [n.casefold() for n in TRAITS]
		):
			data.setdefault("effects", {}).pop(
				next(n for n in TRAITS if n.casefold() == arg.casefold()), None
			)
		elif (
			command == "prayers"
			and action == "interval"
			and arg.isdecimal()
			and 0 < int(arg) <= 100000
		):
			data["interval"] = int(arg)
		else:
			raise ValueError(f"Type {command} alone to see available commands.")
	return "Updated " + command + "."


def clean(raw):
	return re.sub(
		r"^(?:(?:an?|the|blessed|uncursed|cursed|greased|very|thoroughly|rusty|burnt|fireproof|fixed|[+-]?\d+) )+",
		"",
		raw.split(" (")[0],
		flags=re.I,
	)


def nearby(state, db):
	candidates = [
		v
		for _, _, kind, v in reversed(state.get("events", []))
		if kind in ("near", "meal", "taste")
	][:8]
	candidates += state.get("equipped", []) + state.get("items", [])
	choices = []
	for raw in candidates:
		name = clean(raw)
		for query in (
			name,
			name.replace("s of ", " of ", 1),
			name.removesuffix(" corpse"),
			name.removesuffix("s"),
		):
			if not query:
				continue
			row = (
				db.execute(
					"SELECT title FROM pages WHERE folded=? LIMIT 1", (query.casefold(),)
				).fetchone()
				if db
				else (query,)
			)
			if row:
				if row[0] not in choices:
					choices.append(row[0])
				break
	return choices


def timer(data, state):
	last = data["prayer"]
	now = events.turn(state.get("stats", []))
	if last is None:
		return "No prayer recorded. Type prayer TURN to set one."
	if now is None or now < last:
		return f"Last prayer T:{last}. Show turns in NetHack to compare."
	wait = data.get("interval", 1000) - (now - last)
	return f"Last prayer T:{last} · {now-last} turns ago · " + (
		f"reminder in {wait}" if wait > 0 else "reminder due"
	)


def show(kind, data, state, db, width=80):
	profile, grants = innate.grants(state)
	choices, lines = [], []
	if kind=="dashboard":
		return dashboard.summary(data,state,width)
	if kind=="monsters":
		return dashboard.monsters(state,db)
	if kind=="bags":
		return dashboard.bags(data,db)
	if kind == "nearby":
		choices = nearby(state, db)
		lines = [f"[{i}] {v}" for i, v in enumerate(choices, 1)]
		lines += ["Recent mentions and visible inventory. Enter opens an article."]
	elif kind == "abilities":
		lines = [profile or "Connect nhwiki play --live to see abilities.", innate.upcoming(state)]
		lines += [f"{v} · {', '.join(s)}" for v, s in grants.items()]
	elif kind == "prayers":
		lines = [
			timer(data, state),
			f"Reminder interval · {data.get('interval',1000)} turns",
			"Timing alone cannot tell you if prayer is safe. Cooldown, luck,",
			"alignment, location and divine anger can change the outcome.",
			"prayers interval 1200 · change reminder",
			"prayer TURN · correct last turn",
			"Observed prayer turns · "
			+ (", ".join(map(str, data.get("prayers", [])[-10:])) or "none"),
		]
	elif kind == "dungeon":
		book = data.get("dungeon", [])
		here = level(state, data)
		lines = [
			"Here · " + (here or "unknown"),
			"Manual branch override" if data.get("branch") else "Last recognized branch. Use #overview to refresh.",
			"dungeon add altar · use current level",
			"dungeon branch Mines · label Dlvl until dungeon branch clear",
			"dungeon add Sokoban 2 | stash · dungeon delete N",
			"",
		]
		for place in sorted(set(p for p, _ in book), key=lambda p: (p != here, p)):
			lines += [place] + [f"{i}. {v}" for i, (p, v) in enumerate(book, 1) if p == place]
	elif kind == "meals":
		lines = [
			"Likely effects from messages. Check ambiguous changes manually.",
			"meals clear Fire resistance · dismiss an inferred change",
			"",
		]
		lines += [
			f"T:{t if t is not None else '?'} · {k} · {v}"
			for t, k, v in reversed(data.get("meals", []))
		]
	elif kind == "conducts":
		lines = [
			"Check = possible violation. Use #conduct in NetHack to review.",
			"conducts kept Vegan · conducts broken Vegan · conducts clear Vegan",
		]
		for name in events.CONDUCT.values():
			status, t = data.get("conducts", {}).get(name, ["unknown", None])
			lines.append(name + " · " + status + (f" at T:{t}" if t is not None else ""))
	elif kind == "genocides":
		seen = data.get("genocides", [])
		done = {species(v) for v in seen}
		lines = [
			"Wiped out",
			*(seen or ["None observed"]),
			"",
			"Still planned",
			*([v for v in data.get("targets", []) if species(v) not in done] or ["None"]),
			"",
			"genocides plan lich · genocides add lich · genocides remove lich",
		]
	elif kind == "gear":
		lines = ["Before removing gear · recognized sources only"]
		sources = equipment(state.get("equipped", []))
		for trait, items in sources.items():
			backup = (
				len(items) > 1
				or trait in grants
				or trait in data["intrinsics"]
				or data.get("effects", {}).get(trait) == "gain"
			)
			lines += [
				trait + (" · possible backup" if backup else " · only known source"),
				*["  " + item for item in items],
			]
		if not sources:
			lines += ["No recognized equipped effects. Check perm_invent."]
		lines += ["Hidden, clipped or unidentified gear can change this list."]
	return lines, choices
