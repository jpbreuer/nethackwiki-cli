"""Open a companion dashboard without changing terminal preferences."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import uuid

from . import __version__


def detect(env):
	if env.get("TMUX"):
		return "tmux"
	if any(env.get(k) for k in ("STY", "SSH_CONNECTION", "SSH_TTY")):
		return None
	if env.get("KITTY_WINDOW_ID"):
		return "kitty"
	if env.get("WEZTERM_PANE"):
		return "wezterm"
	if env.get("TERM_PROGRAM") == "iTerm.app" and env.get("ITERM_SESSION_ID"):
		return "iterm2"


def invoke(*args, script=None):
	return subprocess.run(args, input=script or "", capture_output=True, text=True,
		check=True, timeout=8).stdout.strip()


def open_pane(kind, cmd, marker, width):
	if kind == "tmux":
		target = os.environ["TMUX_PANE"]
		tag = target + "-" + marker
		if tag in invoke("tmux", "list-panes", "-t", target, "-F", "#{@nhwiki_dashboard}").splitlines():
			return
		size = min(70, width // 3, width - (105 if width >= 145 else 81))
		pane = invoke("tmux", "split-window", "-dhP", "-F", "#{pane_id}", "-t", target,
			"-l", str(size), *cmd)
		invoke("tmux", "set-option", "-p", "-t", pane, "@nhwiki_dashboard", tag)
	elif kind == "iterm2":
		if invoke("osascript", "-", os.ttyname(0), shlex.join(cmd), marker,
				script=ITERM_SCRIPT) not in ("opened", "reused"):
			raise ValueError("unmatched terminal")
	elif kind == "kitty":
		invoke(shutil.which("kitten") or "kitty", "@", "launch", "--type=window",
			"--location=vsplit", "--bias=33", "--keep-focus",
			"--next-to=id:" + os.environ["KITTY_WINDOW_ID"], "--", *cmd)
	elif kind == "wezterm":
		target = os.environ["WEZTERM_PANE"]
		invoke("wezterm", "cli", "split-pane", "--pane-id", target, "--right", "--percent", "33", "--", *cmd)
		invoke("wezterm", "cli", "activate-pane", "--pane-id", target)


def start(mode, args, wiki, state, name, *, manual=True):
	if mode == "off" or (mode == "auto" and os.getenv("NHWIKI_SPLIT") == "0"):
		return
	kind = detect(os.environ) if mode == "auto" else mode
	width = os.get_terminal_size(0).columns
	paths = [str(Path.home()), str(Path(wiki).resolve()), str(Path(state).resolve())]
	token = base64.urlsafe_b64encode(json.dumps(paths).encode()).decode()
	helper = Path(__file__).absolute().with_name("_pane.py")
	cmd = [sys.executable, "-I", str(helper), token]
	if helper.parent.parent.is_file():
		# Python cannot execute a file inside a standalone zip archive by path.
		bootstrap = "import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('nhwiki._pane',run_name='__main__')"
		cmd = [sys.executable, "-I", "-c", bootstrap, str(helper.parent.parent), token]
	reader = ["--manual", "-i", "tracker"] if manual else ["--live", "-i", "dashboard"]
	marker = hashlib.sha256((token + str(manual) + name + __version__).encode()).hexdigest()[:20]
	try:
		if width < 112:
			raise ValueError("narrow pane")
		if not kind and not os.getenv("STY") and not os.getenv("TERM_PROGRAM") == "iTerm.app" and shutil.which("tmux"):
			label = "manual tracker" if manual else "dashboard"
			if input(f"Open the game and {label} in tmux? [y/N] ").strip().lower() in ("y", "yes"):
				kind = "tmux"
		if kind == "tmux" and not os.getenv("TMUX"):
			os.execvp("tmux", ["tmux", "-L", "nhwiki-" + uuid.uuid4().hex, "new-session",
				"-s", "nhwiki", *cmd, "play", *args])
		if kind:
			open_pane(kind, [*cmd, *reader], marker, width)
			return
	except (OSError, EOFError, ValueError, KeyError, subprocess.SubprocessError):
		pass
	print("In another terminal, run nhwiki " + " ".join(reader), file=sys.stderr)


ITERM_SCRIPT = r"""
on run argv
	set sourceTTY to item 1 of argv
	set startCommand to item 2 of argv
	set marker to item 3 of argv
	tell application "iTerm2"
		repeat with w in windows
			repeat with t in tabs of w
				repeat with candidate in sessions of t
					if (tty of candidate as text) is sourceTTY then
						set originPane to candidate
						set originID to unique ID of originPane
						set tagValue to originID & "-" & marker
						repeat with existing in sessions of t
							try
								if (variable existing named "user.nhwikiSource") is tagValue then
									return "reused"
								end if
							end try
						end repeat
						set adjustWidth to false
						try
							set adjustWidth to ((count sessions of t) is 1 and (count tabs of w) is 1 and not (zoomed of w))
							set previousBounds to bounds of w
						end try
						set dashboardPane to (split vertically with same profile originPane command startCommand)
						try
							tell dashboardPane
								set variable named "user.nhwikiSource" to tagValue
								set name to "nhwiki"
							end tell
						end try
						if adjustWidth then
							try
								set totalCols to (columns of originPane) + (columns of dashboardPane)
								set rightSize to totalCols div 3
								if rightSize > 70 then set rightSize to 70
								if totalCols - rightSize < 104 and totalCols ≥ 144 then set rightSize to totalCols - 104
								if totalCols - rightSize < 80 then set rightSize to totalCols - 80
								if rightSize ≥ 30 and rightSize < (columns of dashboardPane) then
									set columns of dashboardPane to rightSize
									if (columns of dashboardPane) is rightSize then set columns of originPane to (totalCols - rightSize)
								end if
							end try
							try
								if bounds of w is not previousBounds then set bounds of w to previousBounds
							end try
						end if
						select originPane
						return "opened"
					end if
				end repeat
			end repeat
		end repeat
	end tell
	return "unmatched"
end run
"""
