"""Optional, local latest-state file. Never copy messages, keys or map cells."""
from .events import Monitor
from contextvars import ContextVar
import hashlib
import json
import os
import tempfile
import sqlite3
from pathlib import Path


manual = ContextVar("manual", default=True)


def manual_only():
	return manual.get() or os.getenv("NHWIKI_MANUAL") == "1"


def tracking_options(parser):
	mode = parser.add_mutually_exclusive_group()
	mode.add_argument("--manual", action="store_true", help="manual tracking (default)")
	mode.add_argument("--live", action="store_true", help="opt into automatic tracking for this session")


def select_mode(options, parser):
	if options.live and os.getenv("NHWIKI_MANUAL") == "1":
		parser.error("Unset NHWIKI_MANUAL before using --live.")
	return manual.set(not options.live)


def path(name):
	key=hashlib.sha256(name.casefold().encode()).hexdigest()
	return Path.home()/".local/share/nhwiki/live"/(key+".json")


def read(name):
	if manual_only():
		return {}
	try:
		with path(name).open("rb") as file:
			data=json.loads(file.read(262144))
		if not isinstance(data,dict) or type(data.get("pid")) is not int or data["pid"]<=0:
			return {}
		os.kill(data["pid"],0)
		for field in ("stats","items","equipped"):
			if not isinstance(data.get(field),list) or not all(isinstance(v,str) and v.isprintable() for v in data[field]):
				return {}
		if any(type(data.get(k, False)) is not bool for k in ("ended", "started")):
			return {}
		if "events" in data:
			if not isinstance(data.get("session"), str) or not isinstance(data["events"], list):
				return {}
			for entry in data["events"]:
				if not isinstance(entry, list) or len(entry)!=4:
					return {}
				seq,tick,kind,value = entry
				if type(seq)!=int or (tick is not None and type(tick)!=int):
					return {}
				if not all(isinstance(s,str) and s.isprintable() and len(s)<=80 for s in (kind,value)):
					return {}
		if not isinstance(data.get("bags",{}),dict) or not isinstance(data.get("sightings",[]),list):
			return {}
		for key,bag in data.get("bags",{}).items():
			if not key.isprintable() or not isinstance(bag,list) or len(bag)!=3:
				return {}
			seq,tick,items=bag
			if type(seq)!=int or (tick is not None and type(tick)!=int) or not isinstance(items,list):
				return {}
			if not all(isinstance(item,str) and item.isprintable() for item in items):
				return {}
		for group in data.get("sightings",[]):
			if not isinstance(group,list) or len(group)!=3 or type(group[2])!=int:
				return {}
			if not all(isinstance(s,str) and s.isprintable() for s in group[:2]):
				return {}
		notice = data.get("notice", "")
		if not isinstance(notice, str) or (notice and not notice.isprintable()):
			return {}
		return data
	except (OSError,ValueError,OverflowError):
		return {}


class Publisher:
	def __init__(self,name,*,auto=False):
		self.runs = None
		self.auto=auto
		self.identity=None
		self.monitor=Monitor()
		self.rules=""
		self.file=path(name)
		self.last=None

	def update(self,stats,items,equipped,*,notice=""):
		data=dict(notice=notice,auto=self.auto,pid=os.getpid(),stats=stats,items=items,equipped=equipped)
		data.update(self.monitor.payload())
		if self.identity:
			data.update(race=self.identity[0], role=self.identity[1], rules=self.rules)
		# Persist transitions before publishing. The reader can miss a short
		# final frame if the game exits between two polls.
		if self.runs is not None and any(data.get(k) and not (self.last or {}).get(k)
				for k in ("started", "ended")):
			from .companion import ingest
			try:
				ingest(self.runs, data)
			except (sqlite3.Error, ValueError, OSError):
				# The reader can retry. A locked tracker must not stop play.
				pass
		if data==self.last:
			return
		self.file.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
		with tempfile.NamedTemporaryFile("w",dir=self.file.parent,delete=False) as f:
			json.dump(data,f)
		os.replace(f.name,self.file)
		self.last=data

	def close(self):
		if self.last and json.loads(self.file.read_bytes()).get("pid")==os.getpid():
			self.file.unlink()
		self.last=None
