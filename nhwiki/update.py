"""Build a fresh index from NetHackWiki's current pages, then replace the old one."""

import gzip
import re
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional

from . import store, templates

DUMP_URL = "https://archive.alt.org/nethackwiki/nethackwiki_current.xml.gz"
_REDIRECT = re.compile(r"\s*#redirect\s*:?\s*\[\[\s*:?([^\]|]+)", re.I)


@contextmanager
def _open_dump(source):
	if source is None:
		request = urllib.request.Request(DUMP_URL, headers={"User-Agent": "nhwiki (offline NetHackWiki reader)"})
		stream = urllib.request.urlopen(request, timeout=60)
	else:
		stream = source.open("rb")
	with stream:
		if source is None or stream.peek(2)[:2] == b"\x1f\x8b":
			with gzip.GzipFile(fileobj=stream, mode="rb") as data:
				yield data
		else:
			yield stream


def _target(page, raw):
	# MediaWiki normalizes the title in <redirect>, but omits the section.
	node = page.find("{*}redirect")
	target = node.get("title", "") if node is not None else ""
	match = _REDIRECT.match(raw)
	if match and "#" not in target:
		title, marker, section = match[1].strip().partition("#")
		target = (target or title) + marker + section
	return target


def _read_dump(db, data, progress):
	symbols = {}
	site = latest = ""
	pages = 0
	has_article = False
	events = ET.iterparse(data, events=("start", "end"))
	_, root = next(events)
	if root.tag.split("}")[-1] != "mediawiki":
		raise ValueError("Expected a MediaWiki XML dump.")
	for event, element in events:
		if event != "end":
			continue
		tag = element.tag.split("}")[-1]
		if tag == "siteinfo":
			site = element.findtext("{*}sitename")
		if tag != "page":
			continue
		if site != "NetHackWiki":
			raise ValueError("Expected a NetHackWiki dump. Check the wiki name in <siteinfo>.")
		ns = element.findtext("{*}ns")
		if ns in ("0", "10", "100"):
			title = element.findtext("{*}title")
			revisions = element.findall("{*}revision")
			if len(revisions) != 1:
				raise ValueError("Use the current-pages dump with one revision per page.")
			revision = revisions[0]
			raw = revision.findtext("{*}text")
			if not title or raw is None:
				raise ValueError("Missing title or revision text in the XML dump.")
			if ns == "10":
				templates.collect_symbol(symbols, title, raw)
			else:
				timestamp = revision.findtext("{*}timestamp", "")
				latest = max(latest, timestamp)
				redirect = _target(element, raw)
				if ns == "0" and not redirect and raw.strip():
					has_article = True
				store.insert(db, title, raw, redirect, revision.findtext("{*}id", ""), timestamp, int(ns))
				pages += 1
				if pages % 2000 == 0:
					progress(f"Read {pages:,} pages…")
		root.clear()
	if not has_article:
		raise ValueError("No articles found in the XML dump.")
	return latest, symbols


def _file_version(path):
	if path.is_symlink() or (path.exists() and not path.is_file()):
		raise ValueError(f"Expected a regular database file at {path}.")
	if path.exists():
		info = path.stat()
		return info.st_ino, info.st_mtime_ns, info.st_size


def update(path: Path, source: Optional[Path] = None, *, progress=print) -> dict[str, str]:
	"""Import a local XML or gzip file, or stream the official dump if omitted."""
	previous = _file_version(path)
	if previous:
		store.connect(path).close()  # Refuse to replace unrelated files.
	path.parent.mkdir(parents=True, exist_ok=True)
	# Keep the staging database on the same filesystem for an atomic rename.
	with TemporaryDirectory(prefix=".nhwiki-", dir=path.parent) as directory:
		staged = Path(directory) / "index.sqlite3"
		with closing(sqlite3.connect(staged)) as db:
			store.create(db)
			progress(f"Reading {source}…" if source else f"Downloading {DUMP_URL}…")
			try:
				with _open_dump(source) as data:
					latest, symbols = _read_dump(db, data, progress)
			except (ET.ParseError, gzip.BadGzipFile, EOFError, zlib.error, HTTPException) as exc:
				raise ValueError(f"Could not read the complete wiki dump ({exc}).") from exc
			metadata = {
				"source": source.name if source else DUMP_URL,
				"imported": datetime.now(timezone.utc).isoformat(timespec="seconds"),
				"latest": latest,
			}
			result = store.finish(db, metadata, symbols, progress)
			db.commit()
		if _file_version(path) != previous:
			raise ValueError("The destination changed during the update. No file replaced.")
		staged.replace(path)
		return result
