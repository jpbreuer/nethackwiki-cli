"""Build a single executable Python archive from the local source tree."""

import shutil
import tempfile
import zipapp
from pathlib import Path


def build():
	root = Path(__file__).resolve().parent
	target = root / "dist" / "nhwiki"
	target.parent.mkdir(exist_ok=True)
	with tempfile.TemporaryDirectory() as directory:
		stage = Path(directory)
		package = stage / "nhwiki"
		package.mkdir()
		for source in (root / "nhwiki").glob("*.py"):
			shutil.copyfile(source, package / source.name)
		shutil.copyfile(root / "LICENSE-NetHack", stage / "LICENSE-NetHack")
		shutil.copyfile(package / "__main__.py", stage / "__main__.py")
		zipapp.create_archive(stage, target, interpreter="/usr/bin/env python3", compressed=True)
	print(target)


if __name__ == "__main__":
	build()
