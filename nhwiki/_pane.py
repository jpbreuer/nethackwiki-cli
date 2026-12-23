"""Start the same installed reader in a second terminal."""
import base64
import json
import os
from pathlib import Path
import sys

if __name__ == "__main__":
	sys.path.insert(0, str(Path(__file__).absolute().parent.parent))
	home, wiki, state = json.loads(base64.urlsafe_b64decode(sys.argv[1]))
	os.environ.update(HOME=home, NHWIKI_DB=wiki, NHWIKI_STATE=state)
	from nhwiki.cli import main
	sys.exit(main(sys.argv[2:]))
