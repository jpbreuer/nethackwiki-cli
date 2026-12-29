"""Offline NetHack 5.0.0 prices from include/objects.h and src/shk.c."""

import random
import textwrap

ITEMS = {
	'scroll': {
		20: ['identify'],
		50: ['light'],
		60: ['enchant weapon', 'blank paper'],
		80: ['enchant armor', 'remove curse'],
		100: ['destroy armor', 'confuse monster', 'scare monster', 'teleportation', 'gold detection', 'food detection', 'magic mapping', 'fire'],
		200: ['create monster', 'taming', 'amnesia', 'earth'],
		300: ['genocide', 'punishment', 'charging', 'stinking cloud'],
	},
	'potion': {
		0: ['uncursed water'],
		20: ['healing'],
		50: ['see invisible', 'booze', 'sickness', 'fruit juice'],
		100: ['restore ability', 'confusion', 'hallucination', 'extra healing', 'sleeping', 'holy or unholy water'],
		150: ['blindness', 'invisibility', 'monster detection', 'object detection', 'gain energy'],
		200: ['speed', 'levitation', 'enlightenment', 'full healing', 'polymorph'],
		250: ['acid', 'oil'],
		300: ['gain ability', 'paralysis', 'gain level'],
	},
	'ring': {
		100: ['adornment', 'protection', 'stealth', 'sustain ability', 'hunger', 'warning', 'protection from shape changers'],
		150: ['gain strength', 'gain constitution', 'increase accuracy', 'increase damage', 'aggravate monster', 'poison resistance', 'cold resistance', 'shock resistance', 'invisibility', 'see invisible'],
		200: ['regeneration', 'searching', 'levitation', 'fire resistance', 'free action', 'slow digestion', 'teleportation'],
		300: ['conflict', 'teleport control', 'polymorph', 'polymorph control'],
	},
	'wand': {
		0: ['any wand after wresting its last charge'],
		100: ['light', 'nothing'],
		150: ['secret door detection', 'enlightenment', 'stasis', 'striking', 'make invisible', 'slow monster', 'speed monster', 'undead turning', 'opening', 'locking', 'probing', 'digging', 'magic missile'],
		175: ['fire', 'cold', 'sleep', 'lightning'],
		200: ['create monster', 'polymorph', 'cancellation', 'teleportation'],
		500: ['wishing', 'death'],
	},
	'spellbook': {
		0: ['blank paper'],
		100: ['light', 'detect monsters', 'healing', 'knock', 'force bolt', 'confuse monster', 'protection', 'jumping'],
		200: ['magic missile', 'cure blindness', 'drain life', 'slow monster', 'wizard lock', 'create monster', 'detect food', 'chain lightning'],
		300: ['sleep', 'cause fear', 'clairvoyance', 'cure sickness', 'haste self', 'detect unseen', 'extra healing', 'remove curse', 'identify', 'stone to flesh'],
		400: ['fireball', 'cone of cold', 'levitation', 'restore ability', 'invisibility', 'detect treasure'],
		500: ['dig', 'charm monster', 'magic mapping'],
		600: ['turn undead', 'polymorph', 'teleport away', 'create familiar'],
		700: ['finger of death', 'cancellation'],
	},
	'amulet': {
		150: ['amulet of ESP', 'amulet of life saving', 'amulet of strangulation', 'amulet of restful sleep', 'amulet versus poison', 'amulet of change', 'amulet of unchanging', 'amulet of reflection', 'amulet of magical breathing', 'amulet of guarding', 'amulet of flying'],
	},
}

HELP = """NetHack 5.0.0 · one unidentified item
In a shell, put nhwiki before each command. In the reader, type it as shown.

price wand 200 12   Buy for 200 gold at Charisma 12
price scroll 10 sell   Sell for 10 gold
price potion   List base prices and possible quotes
price ring 150   Use default Charisma 12
price quiz   Try a random question

Classes: scroll, potion, ring, wand, spellbook, amulet.
Append tourist for a visible shirt, dunce cap or Tourist below level 15. Append angry for an anger surcharge when buying.
Use the full gold quote for one item, before credit or cash limits. Excludes artifacts, mail, novels and quest items. Clear potions are water. Blank scrolls are unlabeled and blank books are plain."""

def handles(term):
	return term.casefold() not in ("identification", "id", "identification guide")

def charisma(c):
	for limit, factor in [(5,(2,1)), (7,(3,2)), (10,(4,3)), (15,(1,1)), (17,(3,4)), (18,(2,3))]:
		if c <= limit:
			return factor
	return 1, 2

def quotes(base, cha, sell, tourist, angry):
	if sell and not base:
		return
	for extra in (False, True):
		factors = [(1, 3 if tourist else 2)] if sell else [charisma(cha)]
		if tourist and not sell:
			factors.append((4, 3))
		if extra:
			factors.append((3, 4) if sell else (4, 3))
		n, d = base or 5, 1
		math = str(n)
		for a, b in factors:
			n *= a
			d *= b
			if a != b:
				math += f" × {a}/{b}" if b != 1 else f" × {a}"
		value = (2*n+d)//(2*d)
		if angry and not sell:
			math += f" → {value} + {(value+2)//3}"
			value += (value+2)//3
		yield value, math, extra

def lookup(term, width=78):
	words = term.lower().split()
	if not words or words == ["help"]:
		lines = HELP.splitlines()
	elif words == ["quiz"]:
		kind = random.choice([k for k in ITEMS if k != "amulet"])
		base = random.choice([b for b in ITEMS[kind] if b])
		cha = random.choice([7, 10, 12, 16, 18, 19])
		price = random.choice(list(quotes(base, cha, False, False, False)))[0]
		lines = [f"Buy one unidentified {kind} for {price} gold at Charisma {cha}.",
			"Which base prices fit? Consider a possible × 4/3 surcharge.",
			f"Check with: nhwiki price {kind} {price} {cha} (omit nhwiki in the reader)"]
	else:
		lines = calculate(words)
	return "\n".join(textwrap.fill(line, width=max(25,width)) for line in lines)

def calculate(words):
	kind = words[0].rstrip("s")
	if kind not in ITEMS:
		raise ValueError("Try price wand 200 12. Type price for supported classes.")
	flags = set(words[1:]) & {"tourist", "angry", "sell", "buy"}
	args = [w for w in words[1:] if w not in flags]
	sell, tourist, angry = (w in flags for w in ("sell", "tourist", "angry"))
	if sell and (angry or "buy" in flags):
		raise ValueError("Use sell alone. Anger only changes buying prices.")
	if len(args)>2 or any(not x.isdecimal() for x in args):
		raise ValueError("Expected class, price and optional Charisma. Try price wand 200 12.")
	target = int(args[0]) if args else None
	cha = int(args[1]) if len(args)>1 else 12
	if target == 0 or not 3 <= cha <= 25:
		raise ValueError("Use a positive price and Charisma from 3 to 25.")
	mode = "Sell · Charisma ignored" if sell else f"Buy · Charisma {cha}"
	lines = [f"{kind.title()} · {mode}" + (" · tourist" if tourist else "") + (" · angry" if angry else ""),
		"Standard and reduced offers" if sell else "Standard and surcharged prices"]
	for base, names in ITEMS[kind].items():
		hits = []
		for value, math, extra in quotes(base, cha, sell, tourist, angry):
			if target is None or value == target:
				label = ("lower offer" if sell else "extra charge") if extra else "standard"
				hits.append(str(value) if target is None else f"{value} gold ({label})  {math} → {value}")
		if hits:
			lines.extend(["", f"Base {base} · " + " / ".join(hits), ", ".join(names)])
	if len(lines)==2:
		lines.append(f"No match for {target} gold. Check quantity and modifiers. Try price {kind}.")
	return lines
