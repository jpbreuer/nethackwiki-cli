"""One selectable row per dashboard detail, including narrow terminal splits."""
import re
from . import innate, kit, species
from .layout import cell_width, clip


def possible(glyph, color):
	def base(c):
		return {"gray": "white", "orange": "red", "yellow": "brown"}.get(
			c, c.removeprefix("bright")
		)

	all_names, matches = [], []
	for (symbol, tint), names in species.INDEX.items():
		if symbol != glyph:
			continue
		all_names.extend(names)
		if base(tint) == base(color):
			matches.extend(names)
	return matches or all_names


def add_link(db, name, lines, choices, label):
	if db:
		row = db.execute(
			"SELECT title FROM pages WHERE folded=? LIMIT 1", (name.casefold(),)
		).fetchone()
		if not row:
			lines.append("    " + label)
			return
		name = row[0]
	choices.append(name)
	lines.append(f"[{len(choices)}] " + label)


def monsters(state, db):
	lines = [
		"Possible matches only · default NetHack 5.0 symbols.",
		"Colors vary. Pets, objects, forms and hallucinations can mislead.",
	]
	choices = []
	for glyph, color, count in state.get("sightings", []):
		lines.append(f"## {glyph} · {color} · {count} visible")
		for name in possible(glyph, color):
			add_link(db, name, lines, choices, name)
	if len(lines) == 2:
		lines.append("No recognizable monster symbols in the visible map.")
	return lines, choices


def bags(data, db):
	from .companion import clean

	lines = [
		"Last visible contents only. Items may have moved.",
		"Same names share one entry. Use bags forget NAME to remove it.",
	]
	choices = []
	for name, (tick, items) in data.get("bags", {}).items():
		lines.append(f"## {name} · T:{tick if tick is not None else '?'}")
		if not items:
			lines.append("Empty when last seen")
		for item in items:
			query = clean(item)
			if (
				db
				and not db.execute(
					"SELECT 1 FROM pages WHERE folded=?", (query.casefold(),)
				).fetchone()
			):
				query = (
					query.replace("s of ", " of ", 1)
					if "s of " in query
					else query.removesuffix("s")
				)
			add_link(db, query, lines, choices, item)
	if not data.get("bags"):
		lines.append("Apply a container and choose Look inside (:) in NetHack.")
	return lines, choices


def summary(data, state, width):
	from . import companion as c

	def fit(line):
		return line if cell_width(line) <= width else clip(line, width - 1) + "…"

	profile, grants = innate.grants(state)
	stats = " ".join(state.get("stats", []))

	def stat(key):
		m = re.search(r"\b" + key + r":\s*([-+\d()]+)", stats)
		return m[1] if m else "?"

	here = c.level(state, data)
	place = here or "Depth unknown"
	if (
		data.get("detected_branch")
		and not data.get("branch")
		and here.startswith(data["detected_branch"] + " ")
	):
		place += " ~"
	lines = []
	if state:

		def gauge(key):
			value = stat(key)
			m = re.fullmatch(r"(\d{1,6})\((\d{1,6})\)", value)
			if not m:
				return key + " " + value
			now, maximum = map(int, m.groups())
			text = f"{key} {now}/{maximum}"
			if width >= 52 and maximum:
				size = min(14, (width - 34) // 2)
				n = max(0, min(size, round(now * size / maximum)))
				text += " " + "█" * n + "░" * (size - n)
			return text

		lines += [
			fit(f"{place} · T:{stat('T')} · {profile}"),
			fit(f"{gauge('HP')}  {gauge('Pw')}  AC {stat('AC')}"),
		]
	else:
		lines += ["Waiting for nhwiki play --live", "Saved checks and notes"]
	choices = []

	def row(name, label, value):
		choices.append(name)
		prefix = f"[{len(choices)}] {label}"
		lines.append(fit(prefix.ljust(16 if width >= 50 else 11) + " " + value))

	equipment = c.equipment(state.get("equipped", []))
	active = (
		set(grants)
		| set(equipment)
		| set(data["intrinsics"])
		| {k for k, v in data.get("effects", {}).items() if v == "gain"}
	)

	def short(name, abbr):
		return abbr + (" +" if name in active else " ?")

	row(
		"gear",
		"Gear",
		short("Magic resistance", "MR")
		+ "  "
		+ short("Reflection", "Refl")
		+ f"  {len(state.get('equipped',[]))} worn/ready",
	)
	nextgrant = innate.upcoming(state).replace("Next XL ", "XL ")
	row("abilities", "Next", nextgrant or "No live level")
	row(
		"intrinsics", "Traits", f"{len(active)} · " + (", ".join(sorted(active)) or "none recorded")
	)
	plan = kit.rows(data)
	have = [
		r
		for r in plan
		if r["done"] or any(kit.matches(n, state.get("items", [])) for n in r["items"])
	]
	missing = next((r["label"] for r in plan if r not in have), "complete")
	row(
		"kit",
		"Kit",
		f"{len(have)}/{len(plan)} · " + ("need " if len(have) < len(plan) else "") + missing,
	)
	last = data["prayer"]
	elapsed = int(stat("T")) - last if last is not None and stat("T").isdigit() else -1
	due = data.get("interval", 1000) - elapsed
	row(
		"prayers",
		"Prayer",
		(f"{elapsed} ago · " + (f"remind in {due}" if due > 0 else "reminder due"))
		if elapsed >= 0
		else ("No record" if last is None else f"T:{last}"),
	)
	checks = data.get("conducts", {})
	check = [k for k, v in checks.items() if v[0] == "check"]
	broken = [k for k, v in checks.items() if v[0] == "broken"]
	row(
		"conducts",
		"Conduct",
		("Check " + ", ".join(check))
		if check
		else ("Broken · " + ", ".join(broken) if broken else f"{len(checks)} reported · #conduct"),
	)
	groups = state.get("sightings", [])
	row(
		"monsters",
		"Map",
		"  ".join(f"{n}×{s} {fg}" for s, fg, n in groups) or "No visible candidates",
	)
	mentions = [v for _, _, k, v in state.get("events", []) if k == "near"]
	row(
		"nearby",
		"Nearby",
		mentions[-1] if mentions else f"{len(state.get('items',[]))} visible items",
	)
	containers = data.get("bags", {})
	row(
		"bags",
		"Bags",
		", ".join(f"{k} ({len(v[1])})" for k, v in containers.items()) or "Look inside with :",
	)
	book = [v for p, v in data.get("dungeon", []) if p == here]
	row("dungeon", "Level", book[-1] if book else "No notes here")
	meals = data.get("meals", [])
	row("meals", "Meals", " · ".join(meals[-1][1:]) if meals else "None observed")
	seen = data.get("genocides", [])
	planned = [
		v for v in data.get("targets", []) if c.species(v) not in {c.species(t) for t in seen}
	]
	row("genocides", "Genocide", f"{len(seen)} seen · {len(planned)} planned")
	row("notes", "Notes", data["notes"][-1].partition("\n")[0] if data["notes"] else "No notes")
	row("live", "Status", "Full stats and inventory")
	lines += ["? = unknown · ~ = inferred branch", "Prayer timer does not confirm safety."]
	return lines, choices
