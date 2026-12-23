"""Optional, local latest-state file. Never copy messages, keys or map cells."""
import hashlib
import json
import os
import tempfile
from pathlib import Path


def path(name):
	key=hashlib.sha256(name.casefold().encode()).hexdigest()
	return Path.home()/".local/share/nhwiki/live"/(key+".json")


def read(name):
	try:
		with path(name).open("rb") as file:
			data=json.loads(file.read(65536))
		if not isinstance(data,dict) or type(data.get("pid")) is not int or data["pid"]<=0:
			return {}
		os.kill(data["pid"],0)
		for field in ("stats","items","equipped"):
			if not isinstance(data.get(field),list) or not all(isinstance(v,str) and v.isprintable() for v in data[field]):
				return {}
		notice = data.get("notice", "")
		if not isinstance(notice, str) or (notice and not notice.isprintable()):
			return {}
		return data
	except (OSError,ValueError,OverflowError):
		return {}


class Publisher:
	def __init__(self,name,*,auto=False):
		self.auto=auto
		self.identity=None
		self.rules=""
		self.file=path(name)
		self.last=None

	def update(self,stats,items,equipped,*,notice=""):
		data=dict(notice=notice,auto=self.auto,pid=os.getpid(),stats=stats,items=items,equipped=equipped)
		if self.identity:
			data.update(race=self.identity[0], role=self.identity[1], rules=self.rules)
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
