"""Command-line interface. Only an explicit update can access the network."""

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import textwrap
import zlib
from contextlib import closing, nullcontext
from pathlib import Path
from urllib.parse import quote

from . import __version__, render, store, tracker, live, companion
from .guide import CLI_HELP
from .runs import Runs


def default_path():
	data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
	return Path(os.environ.get("NHWIKI_DB") or data / "nhwiki" / "wiki.sqlite3")


def parser():
	p = argparse.ArgumentParser(prog="nhwiki", allow_abbrev=False, usage="nhwiki [options] COMMAND or TITLE ...",
		description="Read NetHackWiki offline.\n\n" + CLI_HELP,
		formatter_class=argparse.RawDescriptionHelpFormatter)
	p.add_argument("words", nargs="*", help=argparse.SUPPRESS)
	mode = p.add_mutually_exclusive_group()
	mode.add_argument("-i", "--interactive", action="store_true", help="start an offline session")
	mode.add_argument("-b", "--brief", action="store_true", help="show stats and a short introduction")
	mode.add_argument("-s", "--section", metavar="NAME", help="read a section and its subsections")
	mode.add_argument("--sections", action="store_true", help="list section headings")
	mode.add_argument("--links", action="store_true", help="list internal links in reading order")
	mode.add_argument("--raw", action="store_true", help="show the original wiki markup")
	p.add_argument("-n", "--limit", type=int, default=10, help="maximum results (default 10)")
	p.add_argument("--yes", action="store_true", help="confirm clearing this character with reset")
	p.add_argument("--json", action="store_true", help="output JSON for scripts")
	live.tracking_options(p)
	p.add_argument("--plain", action="store_true", help="use the line prompt in interactive mode")
	p.add_argument("--no-pager", action="store_true", help="print directly to the terminal")
	p.add_argument("--db", type=Path, default=default_path(), help="database path (or set NHWIKI_DB)")
	p.add_argument("--version", action="version", version="%(prog)s " + __version__)
	return p


def display(args, data, text):
	if args.json:
		print(json.dumps(data, ensure_ascii=False))
		return
	text = render.clean(text)
	if not args.no_pager and sys.stdout.isatty() and sys.stdin.isatty() and shutil.which("less"):
		size = shutil.get_terminal_size()
		if text.count("\n") + 2 >= size.lines or any(len(line) > size.columns for line in text.splitlines()):
			subprocess.run(["less", "-FXS"], input=text + "\n", text=True)
			return
	print(text)


def info(args, metadata):
	data = dict(metadata, path=str(args.db), bytes=args.db.stat().st_size)
	for field in ("articles", "redirects", "sources"):
		data[field] = int(data[field])
	display(args, data, "\n".join((
		f"NetHackWiki  ·  {data['articles']:,} articles  ·  {data['redirects']:,} redirects  ·  {data['sources']:,} source listings",
		f"Latest edit   {data['latest'] or 'unknown'}",
		f"Imported      {data['imported']}",
		f"Source        {data['source']}",
		f"Database      {args.db}  ({data['bytes'] / 1048576:.1f} MiB)",
	)))


def article(args, db, query, width, *, saved=False):
	row, body, links, anchor = store.lookup(db, query)
	title = row["title"]
	url = "https://nethackwiki.com/wiki/" + quote(title.replace(" ", "_"), safe="/()'")
	meta = dict(title=title, url=url, revision=row["revision"], timestamp=row["timestamp"],
		credit="NetHackWiki contributors", terms="https://nethackwiki.com/wiki/NetHackWiki:Copyrights")
	if args.raw:
		raw = zlib.decompress(row["source"]).decode()
		display(args, dict(meta, raw=raw), raw)
		return
	if args.links:
		display(args, dict(meta, links=links), "\n".join(links))
		return
	if args.sections:
		items = render.sections(body)
		lines = ["  " * (level - 2) + heading for level, heading in items]
		display(args, dict(meta, sections=[h for _, h in items]), "\n".join(lines) or "No sections.")
		return

	section = store.normalize(args.section) if args.section else anchor
	if args.brief:
		section = ""
		body = render.brief(body)
	elif section:
		try:
			body = render.select(body, section)
		except ValueError:
			if args.section or ("#" in query and not saved):
				raise
			# A redirect may still point to a heading that editors have renamed.
			print(render.clean(f"nhwiki: '{section}' is missing. Showing all of '{title}'."), file=sys.stderr)
			section = ""
	if not body.strip():
		body = "No plain text available. Use --raw to read the wiki markup."
	text = render.wrap(body, width)
	footer = f"NetHackWiki contributors  ·  {url}"
	display(args, dict(meta, section=section, text=body), f"{title}\n{'─' * len(title)}\n{text}\n\n{footer}")


def results(args, db, command, query, width):
	if command == "titles":
		items = [dict(r) for r in store.titles(db, query, args.limit)]
		text = "\n".join(r["title"] + (" → " + r["redirect"] if r["redirect"] else "") for r in items)
	else:
		items = store.search(db, query, args.limit)
		lines = []
		for item in items:
			item["snippet"] = " ".join(item["snippet"].split())
			lines.append(item["title"] + "\n" + textwrap.fill(item["snippet"], width,
				initial_indent="  ", subsequent_indent="  ", max_lines=3, placeholder="…"))
		text = "\n\n".join(lines)
	display(args, items, text or "No matches.")
	return 0 if items else 1


def track(args, command, term):
	if command == "reset" and not args.yes:
		raise ValueError("Use nhwiki -i and type reset to review the active run, or confirm with nhwiki reset --yes.")
	runs = Runs(tracker.state_path(args.db))
	if command == "kit" and term == "help":
		from .kit import HELP
		display(args, HELP, HELP)
	elif command == "bookmarks" and term:
		target = tracker.item(runs.snapshot()["bookmarks"], term, "bookmark")
		with closing(store.connect(args.db)) as db:
			article(args, db, target, output_width(), saved=True)
	elif not term and command in ("tracker", *tracker.PANELS):
		state = {} if live.manual_only() else live.read(runs.name)
		if not state.get("auto") or (state.get("session") and state["session"]==runs.snapshot().get("ignored_session")):
			state = {}
		with closing(store.connect(args.db)) if command in ("nearby","bags","monsters") else nullcontext() as db:
			panel = tracker.panel(runs, command, state, db)
		display(args, panel.data, "\n".join([panel.title, *panel.lines]))
	else:
		needs_wiki = term and (command == "bookmark" or (command == "unbookmark" and not term.isdecimal()))
		with closing(store.connect(args.db)) if needs_wiki else nullcontext() as db:
			message = tracker.change(runs, command, term, db=db, observed=live.read(runs.name) if command in companion.PAGES and not live.manual_only() else {})
		display(args, runs.snapshot() if args.json else None, message)
	return 0


def output_width():
	return max(32, min(96, shutil.get_terminal_size().columns - 1)) if sys.stdout.isatty() else 80


def run(args, p):
	if not 1 <= args.limit <= 1000:
		p.error("Choose a result limit between 1 and 1000.")
	if args.words[:1] == ["interactive"]:
		args.interactive = True
		args.words = args.words[1:]
	if args.yes and (args.interactive or args.words[:1] != ["reset"]):
		p.error("Use --yes only with the reset command.")
	if args.interactive:
		if args.json or args.brief or args.section is not None or args.sections or args.links or args.raw:
			p.error("Interactive mode uses its own display. Omit --json and article options.")
		from .interactive import session
		with closing(store.connect(args.db.expanduser())) as db:
			return session(db, " ".join(args.words).strip(), args.limit, args.plain)
	if not args.words or args.words == ["help"]:
		p.print_help()
		return 0
	args.db = args.db.expanduser()
	word, *rest = args.words
	term = " ".join(rest).strip()
	article_options = args.brief or args.section is not None or args.sections or args.raw or args.links
	if args.section is not None and not args.section.strip():
		p.error("Enter a section heading.")
	if args.yes and article_options:
		p.error("Omit article options when confirming a reset.")
	if word in ("price", "prices") and not article_options:
		from .prices import lookup, handles
		if handles(term):
			if args.json:
				p.error("Price lookup uses text output. Omit --json.")
			print(lookup(term))
			return 0
	if tracker.handles(word, term) and (not article_options or (word == "bookmarks" and term)):
		return track(args, word, term)
	if word not in ("info", "update", "titles", "search", "show"):
		word, rest = "show", args.words
	if word != "show" and article_options:
		p.error("Use article options with a page title.")
	if word == "update":
		if len(rest) > 1:
			p.error("update takes one optional file path.")
		from .update import update
		source = Path(rest[0]).expanduser() if rest else None
		data = update(args.db, source, progress=lambda msg: print(render.clean(msg), file=sys.stderr))
		info(args, data)
		return 0
	if word == "info" and rest:
		p.error("info takes no arguments.")
	query = " ".join(rest).strip()
	if word != "info" and not query:
		p.error(f"{word} needs a title or search terms.")
	width = output_width()
	with closing(store.connect(args.db)) as db:
		if word == "info":
			info(args, dict(db.execute("SELECT * FROM metadata")))
		elif word == "show":
			article(args, db, query, width)
		else:
			return results(args, db, word, query, width)
	return 0


def main(argv=None):
	p = parser()
	try:
		args = sys.argv[1:] if argv is None else argv
		if args[:1] == ["play"]:
			from .play import launch
			return launch(args[1:], default_path())
		options = p.parse_intermixed_args(argv)
		token = live.select_mode(options, p)
		try:
			return run(options, p)
		finally:
			live.manual.reset(token)
	except KeyboardInterrupt:
		print("nhwiki: interrupted.", file=sys.stderr)
		return 130
	except BrokenPipeError:
		# Suppress Python's second flush at shutdown when piping into head.
		os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
		return 0
	except (OSError, sqlite3.Error, ValueError, zlib.error) as exc:
		print(render.clean(f"nhwiki: {exc}"), file=sys.stderr)
		return 1
