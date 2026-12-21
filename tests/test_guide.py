"""Keep the teaching examples usable with the CLI and the topic menu."""

import re
import shlex
import unittest

from nhwiki import cli
from nhwiki.guide import CLI_HELP, GUIDE, plain_help
from nhwiki.layout import cell_width


class GuideTests(unittest.TestCase):
	def test_index_matches_number_keys(self):
		self.assertLessEqual(len(GUIDE), 9)
		index = GUIDE[0][1].splitlines()
		for key, (title, page) in enumerate(GUIDE, 1):
			with self.subTest(topic=title):
				self.assertIn(f"  {key}  {title}", index)
				# Leave space for the header, footer and command prompt.
				self.assertLessEqual(len(page.splitlines()), 15)
				self.assertLess(max(map(cell_width, page.splitlines())), 72)

	def test_both_prompts_teach_find_and_wiki_search(self):
		for guide in (plain_help(), "\n".join(page for _, page in GUIDE)):
			for command in ("/explosion", "find ", "clear", "search ", "links", "sections"):
				self.assertIn(command, guide)
			for key in ("n", "N"):
				self.assertRegex(guide, rf"\b{key}\b")
		self.assertIn("F1", CLI_HELP)

	def test_character_help_in_each_mode(self):
		pages = "\n".join(page for _, page in GUIDE)
		for guide in (CLI_HELP, plain_help(), pages):
			for command in ("tracker", "characters", "bookmarks", "unbookmark",
					"notes edit", "notes delete", "intrinsics", "protection", "prayer", "reset"):
				self.assertIn(command, guide)
		for guide in (plain_help(), pages):
			self.assertRegex(guide, r"\byes\b.*\bconfirm\b")
			self.assertRegex(guide, r"\bno\b.*\bcancel")
		self.assertIn("--yes", CLI_HELP)
		for shortcut in ("Ctrl+B", "Ctrl+L", "Ctrl+R"):
			self.assertIn(shortcut, pages)

	def test_shell_examples_use_real_options(self):
		parser = cli.parser()
		help_text = "\n".join(page for _, page in GUIDE)
		examples = re.findall(r"^  (nhwiki .+?)  +", help_text, re.M)
		self.assertTrue(examples)
		for example in examples:
			if example == "nhwiki --help":
				continue  # argparse would print help and exit.
			with self.subTest(example=example):
				parsed = parser.parse_intermixed_args(shlex.split(example)[1:])
				self.assertTrue(parsed.interactive or parsed.words)
