"""Storage, title resolution and local full-text search."""

import difflib
import json
import re
import sqlite3
import zlib
from pathlib import Path
from urllib.parse import unquote

SCHEMA = 2
APP_ID = 0x4E48574B  # NHWK


def normalize(value):
	return " ".join(value.replace("_", " ").split())


def create(db):
	db.executescript(f"""
		PRAGMA application_id = {APP_ID};
		PRAGMA user_version = {SCHEMA};
		CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
		CREATE TABLE pages(
			id INTEGER PRIMARY KEY, title TEXT UNIQUE NOT NULL, folded TEXT NOT NULL,
			redirect TEXT NOT NULL, revision TEXT, timestamp TEXT, source BLOB, namespace INTEGER
		);
		CREATE INDEX by_name ON pages(folded);
		CREATE TABLE symbols(name TEXT PRIMARY KEY, value TEXT);
	""")
	try:
		db.execute("CREATE VIRTUAL TABLE articles USING fts5(title, body, links UNINDEXED)")
	except sqlite3.OperationalError as exc:
		if "no such module" in str(exc):
			raise ValueError("This Python needs SQLite with full-text search (FTS5) enabled.") from exc
		raise


def check(db):
	if db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
		raise ValueError("This file is not an nhwiki database. Choose another path with --db.")
	if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA:
		raise ValueError("Incompatible database version. Use --db to build a new copy.")


def connect(path: Path):
	if not path.is_file():
		raise ValueError(f"No offline wiki at {path}. Run 'nhwiki update' first.")
	db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
	try:
		check(db)
		db.row_factory = sqlite3.Row
		return db
	except Exception:
		db.close()
		raise


def insert(db, title, raw, redirect, revision, timestamp, namespace=0):
	db.execute("INSERT INTO pages VALUES(NULL, ?, ?, ?, ?, ?, ?, ?)", (
		title, normalize(title).casefold(), redirect, revision, timestamp,
		None if redirect else zlib.compress(raw.encode(), 3), namespace,
	))


def finish(db, metadata, symbols=None, progress=print):
	from .render import render

	total, count = db.execute("SELECT count(*), count(source) FROM pages WHERE namespace = 0").fetchone()
	sources = db.execute("SELECT count(source) FROM pages WHERE namespace = 100").fetchone()[0]
	if not count:
		raise ValueError("No articles found in this dump.")
	if symbols:
		db.executemany("INSERT INTO symbols VALUES(?, ?)", symbols.items())
	progress(f"Formatting and indexing {count:,} articles…")
	rows = db.execute("SELECT id, title, source FROM pages WHERE namespace = 0 AND source IS NOT NULL")
	for i, (page_id, title, data) in enumerate(rows, 1):
		body, links = render(zlib.decompress(data).decode(), symbols)
		db.execute("INSERT INTO articles(rowid, title, body, links) VALUES(?, ?, ?, ?)",
			(page_id, title, body, json.dumps(links, ensure_ascii=False)))
		if i % 1000 == 0:
			progress(f"Indexed {i:,} of {count:,} articles…")
	db.execute("INSERT INTO articles(articles) VALUES('optimize')")
	metadata.update(articles=str(count), redirects=str(total - count), sources=str(sources))
	db.executemany("INSERT INTO metadata VALUES(?, ?)", metadata.items())
	return metadata


def symbols(db):
	"""Snapshots before 0.3 stored the rendered pages but no separate glyph map."""
	if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='symbols'").fetchone():
		return {}
	return dict(db.execute("SELECT name, value FROM symbols"))


def titles(db, query, limit):
	"""Prefer exact and prefix matches. Treat percent and underscore literally."""
	key = normalize(query).casefold()
	return db.execute("""
		SELECT title, redirect FROM pages WHERE instr(folded, ?)
		ORDER BY folded != ?, instr(folded, ?) != 1, namespace, redirect != '', length(title), folded
		LIMIT ?
	""", (key, key, key, limit)).fetchall()


def suggest(db, query):
	hits = titles(db, query, 6)
	if hits:
		return [row["title"] for row in hits]
	names = {row[0]: row[1] for row in db.execute("SELECT folded, title FROM pages")}
	return [names[key] for key in difflib.get_close_matches(query.casefold(), names, 5, 0.65)]


# MediaWiki cannot use certain punctuation marks as page titles.
SYMBOLS = {
	"#": "Hash mark", ".": "Dot", ":": "Colon", "_": "Underscore", "|": "Pipe",
	"<": "Angle bracket", ">": "Angle bracket", "[": "Left square bracket",
	"]": "Right square bracket", "{": "Left curly bracket", "}": "Right curly bracket",
}


def lookup(db, query):
	name = SYMBOLS.get(query, query.removeprefix("#"))
	title, _, section = name.partition("#")
	seen = set()
	while True:
		title = normalize(title)
		if not title:
			raise ValueError("Enter an article title.")
		row = db.execute("""
			SELECT * FROM pages WHERE folded = ?
			ORDER BY title != ?, redirect != '', id LIMIT 1
		""", (title.casefold(), title)).fetchone()
		if not row:
			if seen:
				raise ValueError(f"'{query}' points to '{title}', which is missing from the offline wiki.")
			matches = suggest(db, title)
			hint = "\nTry one of these titles\n  " + "\n  ".join(matches) if matches else ""
			raise ValueError(f"No article named '{title}'.{hint}\nUse 'nhwiki search' to search article text.")
		if not row["redirect"]:
			break
		if row["id"] in seen:
			raise ValueError(f"Redirect loop at '{title}'.")
		seen.add(row["id"])
		title, _, target = row["redirect"].partition("#")
		section = section or target
	if row["namespace"] == 100:
		from .render import render_source
		body, links = render_source(zlib.decompress(row["source"]).decode())
		return dict(row), body, links, normalize(unquote(section))
	article = db.execute("SELECT body, links FROM articles WHERE rowid = ?", (row["id"],)).fetchone()
	return dict(row), article["body"], json.loads(article["links"]), normalize(unquote(section))


def search(db, query, limit):
	"""Quote each word so punctuation and FTS operators are harmless."""
	terms = re.findall(r"[^\W_]+", query)
	if not terms:
		return [dict(title=r["title"], snippet=r["redirect"]) for r in titles(db, query, limit)]
	expr = " ".join('"' + word + '"' for word in terms)
	return [dict(row) for row in db.execute("""
		SELECT title, snippet(articles, 1, '', '', '…', 20) AS snippet
		FROM articles WHERE articles MATCH ?
		ORDER BY title != ? COLLATE NOCASE, bm25(articles, 20, 1), title LIMIT ?
	""", (expr, normalize(query), limit))]
