"""Run python3 -m tests.check_install path/to/nhwiki.whl to test a release offline."""

import argparse
import json
import os
import subprocess
import venv
from pathlib import Path
from tempfile import TemporaryDirectory

from nhwiki import __version__
from tests.test_update import DUMP


def check(wheel):
	with TemporaryDirectory() as folder:
		root = Path(folder)
		venv.create(root / "env", with_pip=True)
		bin_dir = root / "env" / ("Scripts" if os.name == "nt" else "bin")
		# Run outside the checkout so a missing module in the wheel cannot
		# silently fall back to the source tree.
		env = dict(os.environ, NHWIKI_DB=str(root / "wiki.sqlite3"),
			NHWIKI_STATE=str(root / "runs.sqlite3"), PYTHONNOUSERSITE="1")
		env.pop("PYTHONPATH", None)
		subprocess.run([bin_dir / "python", "-Im", "pip", "--isolated", "install",
			"--no-index", "--no-cache-dir", wheel.resolve()], env=env, cwd=root, check=True)

		def run(*args):
			return subprocess.check_output([bin_dir / "nhwiki", *args],
				cwd=root, env=env, text=True).strip()

		assert run("--version") == f"nhwiki {__version__}"
		(root / "sample.xml").write_bytes(DUMP)
		run("update", "sample.xml")
		assert json.loads(run("--json", "Alias"))["title"] == "Fake wand"
		run("bookmark", "Fake wand")
		assert "A test item." in run("bookmarks", "1")
		print(f"nhwiki {__version__} installed and read a saved page offline.")


if __name__ == "__main__":
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("wheel", type=Path)
	check(parser.parse_args().wheel)
