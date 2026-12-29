"""Character records live separately from the replaceable wiki database."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

APP_ID = 0x4E485255  # NHRU
SCHEMA = 1
TRAITS = (
	"Fire resistance", "Cold resistance", "Shock resistance", "Sleep resistance",
	"Poison resistance", "Disintegration resistance", "See invisible", "Telepathy",
	"Speed", "Stealth", "Searching", "Warning", "Teleport control",
	"Magic resistance", "Reflection", "Free action", "Drain resistance",
	"Flying", "Levitation", "Water walking", "Magical breathing", "Invisibility",
	"Teleportation", "Regeneration", "Slow digestion", "Conflict", "Half physical damage",
	"Half spell damage", "Stone resistance", "Sickness resistance", "Acid resistance",
	"Polymorph control", "Jumping", "Swimming", "Displacement", "Clairvoyance", "Infravision",
)


def _empty():
	return dict(bookmarks=[], notes=[], intrinsics=[], protection=None, prayer=None)


def _text(value, label):
	if not isinstance(value, str) or not value.strip():
		raise ValueError(f"Enter a {label}.")
	return value.strip()


def _name(value):
	if not isinstance(value, str) or not value.isprintable():
		raise ValueError("Use printable characters in the character name.")
	name = _text(value, "character name")
	if len(name) > 80:
		raise ValueError("Use at most 80 characters for the character name.")
	return name


def _create(path):
	# Publish a complete database in one step, even when two sessions start at once.
	path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
	with TemporaryDirectory(dir=path.parent) as folder:
		temp = Path(folder) / "runs.sqlite3"
		temp.touch(mode=0o600)
		with closing(sqlite3.connect(temp)) as db, db:
			db.execute(f"PRAGMA application_id = {APP_ID}")
			db.execute(f"PRAGMA user_version = {SCHEMA}")
			db.execute("""CREATE TABLE runs(
				id TEXT PRIMARY KEY, name TEXT NOT NULL, folded TEXT UNIQUE NOT NULL,
				active INTEGER NOT NULL, data TEXT NOT NULL
			)""")
		try:
			os.link(temp, path)
		except FileExistsError:
			pass


class Runs:
	"""Keep this session on its chosen character even if another session switches."""

	def __init__(self, path: Path):
		self.path = Path(path)
		self._id, self._name = "initial", "Hero"
		with self._database() as db:
			if db is not None:
				row = db.execute("SELECT id, name FROM runs WHERE active").fetchone()
				if row:
					self._id, self._name = row

	@property
	def name(self):
		return self._name

	@contextmanager
	def _database(self, write=False):
		if not self.path.exists():
			if not write:
				yield None
				return
			_create(self.path)

		uri = self.path.resolve().as_uri() + ("?mode=rw" if write else "?mode=ro")
		with closing(sqlite3.connect(uri, uri=True)) as db, db:
			try:
				app_id = db.execute("PRAGMA application_id").fetchone()[0]
			except sqlite3.DatabaseError as exc:
				raise ValueError(f"Cannot read character data at {self.path}.") from exc
			if app_id != APP_ID:
				raise ValueError(f"{self.path} is not an nhwiki character database.")
			if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA:
				raise ValueError("Unsupported nhwiki character database version.")
			db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
			yield db

	def names(self):
		with self._database() as db:
			if db is None:
				return [self.name]
			return [row[0] for row in db.execute("SELECT name FROM runs ORDER BY folded")] or [self.name]

	def switch(self, name, *, new=False):
		name = _name(name)
		with self._database(write=True) as db:
			row = db.execute("SELECT id, name FROM runs WHERE folded=?", (name.casefold(),)).fetchone()
			if row and new:
				raise ValueError(f"Character {row[1]} already exists.")
			db.execute("UPDATE runs SET active=0 WHERE active")
			if row:
				key, name = row
				db.execute("UPDATE runs SET active=1 WHERE id=?", (key,))
			else:
				key = uuid4().hex
				db.execute("INSERT INTO runs VALUES(?,?,?,1,?)",
					(key, name, name.casefold(), json.dumps(_empty())))
		self._id, self._name = key, name

	def _load(self, db):
		if db is not None:
			row = db.execute("SELECT data FROM runs WHERE id=?", (self._id,)).fetchone()
			if row:
				return json.loads(row[0])
		if self._id == "initial" and (db is None or not db.execute("SELECT 1 FROM runs").fetchone()):
			return _empty()
		raise ValueError("This run has changed in another session. Select a character again.")

	def snapshot(self):
		with self._database() as db:
			return dict(self._load(db), name=self.name)

	@contextmanager
	def _edit(self):
		# Read inside the write transaction so simultaneous edits keep both changes.
		with self._database(write=True) as db:
			data = self._load(db)
			yield data
			db.execute("""INSERT INTO runs VALUES(?,?,?,1,?)
				ON CONFLICT(id) DO UPDATE SET data=excluded.data""",
				(self._id, self.name, self.name.casefold(), json.dumps(data)))

	def live_boundary(self, session, ended):
		"""Archive a completed character once, even with multiple readers."""
		with self._database(write=True) as db:
			data = self._load(db)
			if session == data.get("ignored_session"):
				return
			previous = data.get("live_session") or data.get("cursor", [None])[0]
			if not ended and previous == session:
				return
			if ended or previous:
				index = 1
				while True:
					suffix = f" (run {index})"
					label = self.name[:80-len(suffix)] + suffix
					if not db.execute("SELECT 1 FROM runs WHERE folded=?", (label.casefold(),)).fetchone():
						break
					index += 1
				db.execute("INSERT INTO runs VALUES(?,?,?,0,?)",
					(uuid4().hex, label, label.casefold(), json.dumps(data)))
				fresh = _empty()
				for key in ("interval", "kit"):
					if key in data:
						fresh[key] = data[key]
				for row in fresh.get("kit", []):
					row["done"] = False
				fresh["previous_run"] = label
				data = fresh
			data["ignored_session" if ended else "live_session"] = session
			db.execute("""INSERT INTO runs VALUES(?,?,?,1,?)
				ON CONFLICT(id) DO UPDATE SET data=excluded.data""",
				(self._id, self.name, self.name.casefold(), json.dumps(data)))

	def reset(self, name=None):
		name = self.name if name is None else _name(name)
		key = uuid4().hex
		with self._database(write=True) as db:
			self._load(db)
			if db.execute("SELECT 1 FROM runs WHERE folded=? AND id!=?", (name.casefold(), self._id)).fetchone():
				raise ValueError(f"Character {name} already exists.")
			# Replace the ID too. Old sessions must not write into the new run.
			db.execute("DELETE FROM runs WHERE id=?", (self._id,))
			db.execute("UPDATE runs SET active=0 WHERE active")
			db.execute("INSERT INTO runs VALUES(?,?,?,1,?)",
				(key, name, name.casefold(), json.dumps(_empty())))
		self._id, self._name = key, name

	def bookmark(self, target):
		target = _text(target, "bookmark target")
		with self._edit() as data:
			if target not in data["bookmarks"]:
				data["bookmarks"].append(target)

	def unbookmark(self, target):
		with self._edit() as data:
			if target not in data["bookmarks"]:
				raise ValueError("This article is not bookmarked.")
			data["bookmarks"].remove(target)

	def note(self, text):
		text = _text(text, "note")
		with self._edit() as data:
			data["notes"].append(text)

	@staticmethod
	def _index(notes, index):
		if type(index) is not int or not 1 <= index <= len(notes):
			raise ValueError("Choose an existing note number.")
		return index - 1

	def edit_note(self, index, text):
		text = _text(text, "note")
		with self._edit() as data:
			notes = data["notes"]
			notes[self._index(notes, index)] = text

	def delete_note(self, index):
		with self._edit() as data:
			notes = data["notes"]
			del notes[self._index(notes, index)]

	def trait(self, name, enabled=None):
		if name not in TRAITS:
			raise ValueError("Unknown intrinsic.")
		if enabled is not None and type(enabled) is not bool:
			raise ValueError("Set the intrinsic on or off.")
		with self._edit() as data:
			current = set(data["intrinsics"])
			if enabled is None:
				enabled = name not in current
			if enabled:
				current.add(name)
			else:
				current.discard(name)
			data["intrinsics"] = [item for item in TRAITS if item in current]

	def set_value(self, field, value):
		if field not in ("protection", "prayer"):
			raise ValueError("Choose protection or prayer.")
		if value is not None and (type(value) is not int or value < 0):
			raise ValueError("Enter a non-negative whole number or clear the value.")
		with self._edit() as data:
			data[field] = value
