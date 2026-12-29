"""Commands shared by the shell, the plain prompt and the full-screen reader."""

import os
import shlex
from dataclasses import dataclass
from pathlib import Path

from . import live, render, store, kit, innate, companion
from .runs import TRAITS, Runs

PANELS = ("bookmarks", "notes", "intrinsics", "characters", "kit", "kits", "live", *companion.PAGES)
FIELDS = {"protection": "Protection bonus", "prayer": "Last prayer turn"}


def handles(command, term):
	# Keep ordinary article lookups such as "prayer" working.
	if command in FIELDS:
		return term.casefold() == "clear" or (bool(term) and not term[0].isalpha())
	if command in ("character", "intrinsic") and not term:
		return False
	return command in PANELS or command in (
		"tracker", "character", "new", "bookmark", "unbookmark", "note", "intrinsic", "reset",
	)


def state_path(wiki):
	wiki = wiki.resolve()
	path = Path(os.environ.get("NHWIKI_STATE") or (str(wiki) + ".runs.sqlite3")).expanduser()
	if path.resolve() == wiki:
		raise ValueError("Choose a different file for NHWIKI_STATE and the wiki.")
	return path


def destination(title, body, section):
	"""Use the heading's original spelling for all aliases of a section."""
	if not section:
		return title
	key = store.normalize(section).casefold()
	for _, heading in render.sections(body):
		if store.normalize(heading).casefold() == key:
			return title + "#" + heading
	return title + "#" + section  # Source listings use line numbers.


def resolve(db, query):
	row, body, _, section = store.lookup(db, query)
	if section:
		try:
			render.select(body, section)
		except ValueError:
			if "#" in query:
				raise
			section = ""  # A redirect may refer to a renamed heading.
	return destination(row["title"], body, section)


def number(text):
	if not text.isdecimal() or len(text) > 16:
		raise ValueError("Enter a non-negative whole number.")
	return int(text)


def item(items, text, label):
	index = number(text)
	if not 1 <= index <= len(items):
		raise ValueError(f"Choose an existing {label} number.")
	return items[index - 1]


def intrinsic(term):
	words = term.casefold().split()
	enabled = None
	if words and words[-1] in ("on", "off"):
		enabled = words.pop() == "on"
	key = " ".join(words)
	if key.isdecimal():
		return item(TRAITS, key, "intrinsic"), enabled
	key = {"mr": "magic resistance", "magic": "magic resistance", "teleport": "teleportation"}.get(key, key)
	hits = [name for name in TRAITS if key and name.casefold().startswith(key)]
	if not hits:
		raise ValueError("Type intrinsics to see the list, or try intrinsic fire on.")
	if len(hits) > 1:
		raise ValueError("Which intrinsic? " + ", ".join(hits))
	return hits[0], enabled


@dataclass
class Panel:
	title: str
	lines: list
	choices: list
	data: object


def counters(data):
	return "    ".join(f"{label} {data[key] if data[key] is not None else '—'}"
		for key, label in FIELDS.items())


def panel(runs: Runs, kind, observed=None, db=None, width=80):
	manual = live.manual_only()
	if manual:
		observed = None
		if kind == "dashboard":
			kind = "tracker"
		if kind in ("live", "nearby", "monsters", "abilities", "gear", "meals", "bags"):
			return Panel("Manual mode", ["Live tracking is disabled. Use tracker to record your own checks."], [], {})
	title = f"{kind.capitalize()} · {runs.name}"
	choices = []
	if kind == "characters":
		choices = runs.names()
		lines = [f"[{i}] {name}" + ("  (active)" if name == runs.name else "")
			for i, name in enumerate(choices, 1)]
		lines += ["", "Use character NAME to switch or new NAME to start a separate run."]
		return Panel(title, lines, choices, choices)
	data = runs.snapshot()
	traits = data["intrinsics"]
	inventory = (observed or {}).get("items", [])
	worn = (observed or {}).get("equipped", [])
	profile, grants = innate.grants(observed)
	state = observed or {}
	if kind in companion.PAGES:
		lines, choices = companion.show(kind,data,state,db,width)
		return Panel(title,lines,choices,lines)
	gear = companion.equipment(worn)
	effects = {} if manual else data.get("effects",{})
	active = list(dict.fromkeys([*traits, *grants, *gear, *(k for k,v in effects.items() if v=="gain")]))
	rows = kit.rows(data)
	def mark(row):
		if row["done"]:
			return "x"
		return "+" if any(kit.matches(name, inventory) for name in row["items"]) else " "
	progress = f"{sum(mark(row) != ' ' for row in rows)}/{len(rows)}"
	if kind == "tracker":
		choices = list(PANELS)
		lines = [f"[1] Bookmarks   {len(data['bookmarks'])}", f"[2] Notes       {len(data['notes'])}",
			f"[3] Intrinsics  {len(active)} of {len(TRAITS)}", "[4] Characters",
			f"[5] Ascension kit  {progress}", "[6] Saved kits", "[7] Live game",
			*[f"[{i}] {label}" for i,label in enumerate(companion.LABELS,8)], "",
			counters(data), "Active · " + (", ".join(active) or "No intrinsics checked")]
		if manual:
			title = "Manual tracker · " + runs.name
			entries = [(key, label) for key, label in zip(companion.PAGES, companion.LABELS)
				if key in ("prayers", "dungeon", "genocides", "conducts")]
			choices = choices[:6] + [key for key, _ in entries]
			lines = lines[:6] + [f"[{i}] {label}" for i, (_, label) in enumerate(entries, 7)] + lines[len(PANELS):]
		if data.get("previous_run"):
			lines += ["", "Previous run saved under Characters · " + data["previous_run"]]
		if data["notes"]:
			lines += ["", "Latest note", "  " + data["notes"][-1].replace("\n", "\n  ")]
		lines += ["", "Type note TEXT to add a note. Type new NAME to keep this run.",
			"Use reset to clear this character after confirmation."]
		if observed:
			lines += ["", "Live game", profile, innate.upcoming(observed), companion.timer(data, observed), *observed["stats"]]
	elif kind == "kit":
		title = f"Ascension kit · {runs.name} · {progress}"
		choices = [row["label"] for row in rows]
		lines = [f"[{i}] [{mark(row)}] {row['label']} · " + " / ".join(row["items"]) for i,row in enumerate(rows,1)]
		lines += ["", "Enter checks a row. → chooses an article. Type kit help for editing.",
			"x = checked by you" if manual else "x = checked by you    + = seen in inventory"]
		data = rows
	elif kind == "kits":
		choices = data = kit.plans(runs)
		lines = [f"[{i}] {name}" for i,name in enumerate(choices,1)]
		lines += ["", "kit save NAME saves your plan. Select one to load an unchecked copy.",
			"Loading replaces this run’s checklist. Save your edits first."]
	elif kind == "live":
		run = data
		data = observed or {}
		lines = (["Live · " + runs.name, profile, *data["stats"], "", "Equipped", *worn,
			"", "Inventory", *inventory] if data else ["No connected game. Start nhwiki play --live in another terminal.",
			f"Use the same profile with nhwiki play --live --character {shlex.quote(runs.name)}."])
		if data:
			summary = ["Expected · " + ", ".join(grants)] if grants else []
			summary += [innate.upcoming(data), companion.timer(run, data)]
			for trait in ("Magic resistance","Reflection"):
				if len(gear.get(trait,[]))==1 and trait not in traits:
					summary.append(f"Only known {trait.lower()} · {gear[trait][0]}")
			if data.get("role") in ("Knight", "Priest", "Priestess"):
				summary.append("#turn · Turn undead")
			if data.get("role") in ("Priest", "Priestess"):
				summary.append("Recognize blessed, uncursed and cursed items")
			lines[2 + len(data["stats"]):2 + len(data["stats"])] = summary
		if data.get("notice"):
			lines.insert(1,data["notice"])
		lines += ["", "live off disconnects. Manual checks stay saved."]
	elif kind == "intrinsics":
		choices = list(TRAITS)
		lines = [f"[{i}] [{'x' if name in traits else ' '}] {name}" for i, name in enumerate(choices, 1)]
		for i,name in enumerate(choices):
			origins = list(grants.get(name, []))
			if effects.get(name)=="gain":
				origins.append("message")
			elif effects.get(name)=="loss":
				lines[i] += " · possible loss"
			if name in gear:
				origins.append("gear")
			if origins:
				lines[i] = lines[i].replace("[ ]","[+]",1) + " (" + ", ".join(origins) + ")"
		if profile:
			title += " · " + profile
		lines += ["", "x = checked by you" if manual else "x = manual, + = inferred from race, role, gear or messages.", counters(data), "Try intrinsic fire on, protection N or prayer TURN.",
			"Use clear in place of a number to remove it."]
		data = {key: data[key] for key in ("intrinsics", *FIELDS)}
		if grants:
			data["automatic"] = grants
	elif kind == "notes":
		data = data["notes"]
		lines = []
		for i, text in enumerate(data, 1):
			lines.append(f"{i}. " + text.replace("\n", "\n   "))
		lines = (lines or ["No notes yet."]) + ["", "Use note TEXT, notes edit N TEXT or notes delete N."]
	elif kind == "bookmarks":
		choices = data = data["bookmarks"]
		lines = [f"[{i}] {target}" for i, target in enumerate(choices, 1)]
		lines = (lines or ["No bookmarks yet."]) + ["", "Use bookmark TITLE to save or unbookmark N to remove."]
	else:
		raise ValueError("Unknown tracker page.")
	return Panel(title, lines, choices, data)


def change(runs: Runs, command, term, *, db=None, current="", observed=None):
	"""Apply one change. The caller must confirm a reset before calling."""
	if command in companion.PAGES:
		return companion.change(runs,command,term,observed or {})
	if command == "kit":
		return kit.change(runs,term)
	if command in ("kits","live"):
		raise ValueError("Use nhwiki -i for this action.")
	if command in ("character", "new"):
		runs.switch(term, new=command == "new")
		return f"Playing as {runs.name}."
	if command == "reset":
		session = None if live.manual_only() else live.read(runs.name).get("session")
		runs.reset(term or None)
		if session:
			with runs._edit() as fresh:
				fresh["ignored_session"] = session
		return f"Started a fresh run for {runs.name}."
	if command in ("bookmark", "unbookmark"):
		if command == "unbookmark" and term.isdecimal():
			target = item(runs.snapshot()["bookmarks"], term, "bookmark")
		else:
			target = resolve(db, term) if term else current
		if not target:
			raise ValueError(f"Open an article first or type {command} TITLE.")
		if command == "bookmark":
			runs.bookmark(target)
			return f"Bookmarked {target} for {runs.name}."
		runs.unbookmark(target)
		return f"Removed {target} from bookmarks."
	if command == "note":
		runs.note(render.clean(term))
		return f"Saved note for {runs.name}."
	if command == "notes":
		action, _, rest = term.partition(" ")
		index, _, text = rest.strip().partition(" ")
		if action.casefold() == "edit" and text:
			runs.edit_note(number(index), render.clean(text))
			return f"Updated note {index}."
		if action.casefold() == "delete" and index and not text:
			runs.delete_note(number(index))
			return f"Deleted note {index}."
		raise ValueError("Use note TEXT, notes edit N TEXT or notes delete N.")
	if command == "intrinsic":
		name, enabled = intrinsic(term)
		runs.trait(name, enabled)
		status = "on" if name in runs.snapshot()["intrinsics"] else "off"
		return f"{name} {status}."
	if command in FIELDS:
		value = None if term.casefold() == "clear" else number(term)
		runs.set_value(command, value)
		return f"{FIELDS[command]} {value if value is not None else 'cleared'}."
	raise ValueError(f"Type {command} without extra words.")
