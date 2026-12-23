"""Relay a game terminal unchanged and observe only its output."""

import errno
import fcntl
import os
import pty
import select
import signal
import termios
import time
import tty
import struct
from contextlib import suppress


def _foreground(argv, env):
	# Like an interactive shell, keep the PTY's session leader separate
	# from the game. Otherwise macOS ignores the game's suspend signal.
	game = os.fork()
	if not game:
		os.setpgid(0, 0)
		signal.signal(signal.SIGTTOU, signal.SIG_IGN)
		os.tcsetpgrp(0, os.getpid())
		signal.signal(signal.SIGTTOU, signal.SIG_DFL)
		os.execvpe(argv[0], argv, env)

	def forward(sig, frame):
		with suppress(ProcessLookupError):
			os.kill(game, signal.SIGSTOP if sig == signal.SIGTSTP else sig)

	signal.signal(signal.SIGHUP, forward)
	signal.signal(signal.SIGTSTP, forward)
	while True:
		_, state = os.waitpid(game, os.WUNTRACED)
		if not os.WIFSTOPPED(state):
			os._exit(_exit_code(state))
		os.kill(os.getpid(), signal.SIGSTOP)
		os.kill(game, signal.SIGCONT)


def _exit_code(state):
	code = os.waitstatus_to_exitcode(state)
	return code if code >= 0 else 128 - code


def dimensions(fd):
	return fcntl.ioctl(fd, termios.TIOCGWINSZ, bytes(8))


def run(argv, observer, *, env=None, grid=None):
	"""Forward bytes immediately. Check for status changes after each batch."""
	saved = termios.tcgetattr(0)
	size = struct.pack("HHHH", *grid, 0, 0) if grid else dimensions(0)
	pid, master = pty.fork()
	if not pid:
		try:
			termios.tcsetattr(0, termios.TCSANOW, saved)
			fcntl.ioctl(0, termios.TIOCSWINSZ, size)
			_foreground(argv, env or os.environ)
		except BaseException as exc:
			with suppress(OSError):
				os.write(2, (str(exc) + "\r\n").encode())
			os._exit(127)

	def restore():
		try:
			with suppress(OSError):
				observer.close()
		finally:
			with suppress(termios.error):
				termios.tcsetattr(0, termios.TCSANOW, saved)

	# A wakeup pipe lets a resize or a stopped child wake select() even while
	# the game is waiting for input. No keystrokes are sent to force redraws.
	wake, notify = os.pipe()
	handlers = {}
	previous_fd = -1
	status = None
	try:
		os.set_blocking(master, False)
		os.set_blocking(notify, False)
		previous_fd = signal.set_wakeup_fd(notify)
		for sig in (signal.SIGCHLD, signal.SIGWINCH, signal.SIGTSTP,
				signal.SIGHUP, signal.SIGTERM, signal.SIGINT, signal.SIGQUIT):
			handlers[sig] = signal.signal(sig, lambda *_: None)
		tty.setraw(0, termios.TCSANOW)
		def resize():
			if not grid:
				fcntl.ioctl(master, termios.TIOCSWINSZ, dimensions(0))
			observer.resize()

		pending = bytearray()
		deadline = None
		while True:
			child, state = os.waitpid(pid, os.WNOHANG | os.WUNTRACED)
			if child:
				if os.WIFSTOPPED(state):
					restore()
					os.kill(os.getpid(), signal.SIGSTOP)
					tty.setraw(0, termios.TCSANOW)
					os.kill(pid, signal.SIGCONT)
					resize()
					deadline = time.monotonic()
					continue
				status = state

			timeout = None if deadline is None else max(0, deadline - time.monotonic())
			if status is None:
				readers = [wake, master]
				if len(pending) < 65536:
					readers.append(0)
				ready, writable, _ = select.select(readers, [master] if pending else [], [], timeout)
			else:
				# Drain the last output even if waitpid won the race with read.
				ready, writable = [master], []

			if wake in ready:
				for sig in os.read(wake, 4096):
					if sig == signal.SIGWINCH:
						resize()
						deadline = deadline or time.monotonic() + .012
					elif sig == signal.SIGTSTP:
						os.kill(pid, sig)
					elif sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT, signal.SIGQUIT):
						return 128 + sig
			if master in ready:
				while True:
					try:
						chunk = os.read(master, 65536)
					except BlockingIOError:
						break
					except OSError as exc:
						if exc.errno != errno.EIO:
							raise
						chunk = b""
					if not chunk:
						if status is None:
							_, status = os.waitpid(pid, 0)
						break
					view = memoryview(chunk)
					while view and not grid:
						view = view[os.write(1, view):]
					observer.feed(chunk)
					deadline = deadline or time.monotonic() + .012
					if status is None and time.monotonic() >= deadline:
						break

			if deadline is not None and (status is not None or time.monotonic() >= deadline):
				observer.refresh()
				deadline = None
			if status is not None:
				return _exit_code(status)

			if 0 in ready:
				data = os.read(0, 4096)
				if not data:
					return 128 + signal.SIGHUP
				pending.extend(observer.keys(data) if grid else data)
			if master in writable:
				with suppress(BlockingIOError):
					del pending[:os.write(master, pending)]
	finally:
		try:
			restore()
		finally:
			if status is None:
				# Give the game its normal terminal hangup, including on a failed draw.
				with suppress(ProcessLookupError):
					os.kill(pid, signal.SIGHUP)
					os.kill(pid, signal.SIGCONT)
			os.close(master)
			if status is None:
				with suppress(ChildProcessError):
					os.waitpid(pid, 0)
			signal.set_wakeup_fd(previous_fd)
			for sig, handler in handlers.items():
				signal.signal(sig, handler)
			os.close(notify)
			os.close(wake)
