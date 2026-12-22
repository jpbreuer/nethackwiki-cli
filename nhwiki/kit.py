"""Per-run checklists and reusable plans without completion state."""
import json
import re

DEFAULT = (
	("Unlocking tool", "Skeleton key", "Lock pick", "Credit card"),
	("Light source", "Magic lamp", "Oil lamp", "Brass lantern"),
	("Digging tool", "Pick-axe", "Dwarvish mattock", "Wand of digging"),
	("Instrument", "Wooden flute", "Wooden harp", "Bugle", "Leather drum"),
	("Magic resistance", "Cloak of magic resistance", "Gray dragon scale mail"),
	("Reflection", "Amulet of reflection", "Shield of reflection", "Silver dragon scale mail"),
	("Levitation", "Ring of levitation", "Levitation boots"),
	("Free action", "Ring of free action"),
	("Speed", "Speed boots"),
	("Cure ailments", "Unicorn horn"),
	("Stoning cure", "Lizard corpse"),
	("Luck", "Luckstone"),
	("Emergency healing", "Potion of full healing"),
	("Escape", "Wand of teleportation", "Scroll of teleportation"),
	("Portal detection", "Scroll of gold detection", "Crystal ball"),
	("Conflict", "Ring of conflict"),
	("Ranged attack", "Wand of death"),
	("Storage", "Bag of holding"),
	("Holy water", "Potion of holy water"),
	("Food", "K-ration", "Food ration"),
)


def fresh(plan=DEFAULT):
	return [dict(label=label, items=items, done=False) for label,*items in plan]


def rows(data):
	return data["kit"] if "kit" in data else fresh()


def index(values, text):
	if not text.isdecimal() or len(text)>6 or not 1<=int(text)<=len(values):
		raise ValueError("Choose a number from the list.")
	return int(text)-1


def text(value):
	value=value.strip()
	if not value or not value.isprintable() or len(value)>120:
		raise ValueError("Enter 1 to 120 printable characters.")
	return value


def plans(runs):
	with runs._database() as db:
		if db is None or not db.execute("SELECT 1 FROM sqlite_master WHERE name='plans'").fetchone():
			return []
		return [r[0] for r in db.execute("SELECT name FROM plans ORDER BY name COLLATE NOCASE")]


def change(runs, term):
	op, _, rest=term.strip().partition(" ")
	op=op.lower()
	rest=rest.strip()
	if op in ("save","replace","forget"):
		name=text(rest)
		with runs._database(write=True) as db:
			db.execute("CREATE TABLE IF NOT EXISTS plans(name TEXT PRIMARY KEY COLLATE NOCASE, body TEXT)")
			if op=="forget":
				if not db.execute("DELETE FROM plans WHERE name=?",(name,)).rowcount:
					raise ValueError("No such kit.")
				return "Deleted template "+name
			plan=[[r["label"],*r["items"]] for r in rows(runs._load(db))]
			exists=db.execute("SELECT 1 FROM plans WHERE name=?",(name,)).fetchone()
			if op=="replace" and not exists:
				raise ValueError("No such kit. Try kit save NAME.")
			if op=="save" and exists:
				raise ValueError("Already saved. Use kit replace NAME to overwrite it.")
			db.execute("INSERT OR REPLACE INTO plans VALUES(?,?)",(name,json.dumps(plan)))
		return "Saved template "+name
	if op=="use":
		with runs._database() as db:
			found=db and db.execute("SELECT 1 FROM sqlite_master WHERE name='plans'").fetchone() and db.execute(
				"SELECT body FROM plans WHERE name=?",(text(rest),)).fetchone()
			if not found:
				raise ValueError("No such template. Type kits to list them.")
			plan=json.loads(found[0])
	with runs._edit() as data:
		kit=data.setdefault("kit",fresh())
		if op in ("default","use"):
			data["kit"]=fresh(DEFAULT if op=="default" else plan)
			return "Loaded a fresh checklist."
		if op=="add":
			label,*items=[text(v) for v in rest.split("|")]
			kit.append(dict(label=label,items=items or [label],done=False))
			return "Added "+label
		if op.isdecimal():
			rest,op=term,"toggle"
		n,_,arg=rest.partition(" ")
		i=index(kit,n)
		row=kit[i]
		items=row["items"]
		if op=="toggle" and arg in ("","on","off"):
			row["done"]=arg=="on" if arg else not row["done"]
			return ("Checked " if row["done"] else "Unchecked ")+row["label"]
		if op=="remove" and not arg:
			del kit[i]
		elif op=="rename":
			row["label"]=text(arg)
		elif op=="append":
			items.append(text(arg))
		elif op in ("edit","drop"):
			m,_,value=arg.partition(" ")
			j=index(items,m)
			if op=="edit":
				items[j]=text(value)
			elif len(items)>1 and not value:
				del items[j]
			else:
				raise ValueError("Keep one item or use kit remove N for the whole row.")
		else:
			raise ValueError("Try kit 1, kit append 1 Candle or kit edit 1 2 Magic lamp.")
		return "Updated "+row["label"]


def matches(title, inventory):
	# Match a complete identified name. Never infer contents of containers.
	target=title.casefold()
	for raw in inventory:
		name=raw.casefold().split(" (")[0]
		name=re.sub(r"^(?:(?:an?|the|blessed|uncursed|cursed|greased|very|thoroughly|rusty|burnt|fireproof|fixed|[+-]?\d+) )+","",name)
		if name in (target,target+"s",target.replace(" of ","s of ",1)):
			return True
	return False

HELP = """Enter or kit N toggles a row. Use kit N on or kit N off to set it.
→ or kit open N lists the articles. Enter opens one. ← returns.
kit add Light | Magic lamp | Oil lamp
kit rename 2 Spare light
kit append 2 Candle
kit edit 2 1 Magic lamp
kit drop 2 1    Remove the first option in row 2
kit remove 2    Remove row 2
kit save NAME   Save the plan without check marks
kit replace NAME / kit forget NAME   Overwrite or delete a plan
kits            Select a saved plan
kit use NAME / kit default    Replace current rows and clear checks
Use article titles as items. Quote the whole add argument in a shell."""
