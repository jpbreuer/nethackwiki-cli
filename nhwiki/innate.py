"""Standard NetHack src/attrib.c grants, plus Knight jumping from u_init.c."""
import re
import subprocess

RACES = {
	"Human": {},
	"Dwarf": {"Infravision": 1},
	"Gnome": {"Infravision": 1},
	"Elf": {"Infravision": 1, "Sleep resistance": 4},
	"Orc": {"Infravision": 1, "Poison resistance": 1},
}
ROLES = {
	"Archeologist": {"Searching": 1, "Stealth": 5, "Speed": 10},
	"Barbarian": {"Poison resistance": 1, "Speed": 7, "Stealth": 15},
	"Caveman": {"Speed": 7, "Warning": 15},
	"Healer": {"Poison resistance": 1, "Warning": 15},
	"Knight": {"Jumping": 1, "Speed": 7},
	"Monk": {"Speed": 1, "Sleep resistance": 1, "See invisible": 1,
		"Poison resistance": 3, "Stealth": 5, "Warning": 7, "Searching": 9,
		"Fire resistance": 11, "Cold resistance": 13, "Shock resistance": 15,
		"Teleport control": 17},
	"Priest": {"Warning": 15, "Fire resistance": 20},
	"Ranger": {"Searching": 1, "Stealth": 7, "See invisible": 15},
	"Rogue": {"Stealth": 1, "Searching": 10},
	"Samurai": {"Speed": 1, "Stealth": 15},
	"Tourist": {"Searching": 10, "Poison resistance": 20},
	"Valkyrie": {"Cold resistance": 1, "Stealth": 3, "Speed": 7},
	"Wizard": {"Warning": 15, "Teleport control": 17},
}
OLD = {
	"Archeologist": {"Stealth": 1, "Speed": 1, "Searching": 10},
	"Valkyrie": dict(ROLES["Valkyrie"], Stealth=1),
}
ADJECTIVES = dict(human="Human", dwarven="Dwarf", gnomish="Gnome", elven="Elf", orcish="Orc")
NAMES = dict(Cavewoman="Caveman", Priestess="Priest")
ROLE = "|".join([*ROLES, *NAMES])
RACE = "|".join(ADJECTIVES)
PAIR = rf"({RACE}) ({ROLE})\b"
DESCRIPTION = re.compile(r"\bYou are (?:actually )?an? [^.]{0,80}?" + PAIR)
RESTORE = re.compile(r", the (?:\w+ ){0,3}" + PAIR + r", welcome back to NetHack")
RANK = re.compile(rf"\bYou are (?:actually )?an? ({ROLE}), level \d+ (?:(?:fe)?male )?(human|dwarf|gnome|elf|orc)\b")


def rules(binary):
	try:
		result = subprocess.run([binary, "--version"], stdin=subprocess.DEVNULL,
			stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=2)
	except (OSError, subprocess.TimeoutExpired):
		return ""
	match = re.search(rb"NetHack (?:Version )?(3\.6|5\.0)\.", result.stdout, re.I)
	return match[1].decode() if match else ""


def identify(lines):
	# Remove curses borders and the inventory column before joining wrapped text.
	text = " ".join(" ".join((line[1:81].rstrip("│|") if line.startswith(("│", "|", "x")) else line[:80]).strip().split()) for line in lines)
	text = " ".join(text.split())
	match = RESTORE.search(text) or DESCRIPTION.search(text)
	if match:
		return ADJECTIVES[match[1]], match[2]
	match = RANK.search(text)
	if match:
		return match[2].title(), match[1]
	return None


def grants(state, *, future=False):
	"""Return a profile label and all applicable sources, without changing saved checks."""
	if not state:
		return "" if future else ("", {})
	race, role = state.get("race"), state.get("role")
	if race not in tuple(RACES) or role not in (*ROLES, *NAMES):
		if future:
			return ""
		return "Race and role unknown. Try Ctrl+X in NetHack.", {}
	key = NAMES.get(role, role)
	version = state.get("rules")
	table = ROLES[key]
	if key in OLD:
		if version == "3.6":
			table = OLD[key]
		elif version != "5.0":
			# Show only grants shared by both versions.
			table = {k: max(v, OLD[key][k]) for k, v in table.items()}
	match = re.search(r"\b(?:Xp|Exp|XL):\s*(\d+)\b", " ".join(state["stats"]), re.I)
	level = int(match[1]) if match and len(match[1]) <= 2 else 0
	label = f"{race} · {role} · XL {level or '?'}"
	if key in OLD and version not in ("3.6", "5.0"):
		label += " · shared rules only"
	if future:
		if not level:
			return "Show experience level to predict the next grant."
		pending = [(n, name, origin) for origin, abilities in ((race, RACES[race]), (role, table))
			for name, n in abilities.items() if n > level]
		if not pending:
			return "No further known level grants."
		first = min(pending)[0]
		return f"Next XL {first} · " + ", ".join(f"{name} ({origin})" for n,name,origin in pending if n==first)
	sources = {}
	for origin, abilities in ((race, RACES[race]), (role, table)):
		for name, threshold in abilities.items():
			if threshold <= max(1, level):
				sources.setdefault(name, []).append(f"{origin} XL {threshold}")
	return label, sources


def upcoming(state):
	return grants(state, future=True)
