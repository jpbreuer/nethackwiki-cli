import unittest

from nhwiki import render


class RenderTests(unittest.TestCase):
	def test_maps_preserve_spacing_and_symbols(self):
		text, _ = render.render("{{gray|<replacecharsblock>\n|={{black|x}}\n\n|...|\n| < |\n</replacecharsblock>}}")
		self.assertEqual(text, "    |...|\n    | < |")
		self.assertEqual(render.wrap(text, 3), text)

	def test_table_and_math(self):
		raw = '{| class="example"\n!Name!!Cost\n|-\n|[[item|thing]] || 10<sup>2</sup>\n|-\n|-1\n|0\n|}'
		body, links = render.render(raw)
		self.assertEqual(links, ["item"])
		self.assertIn("thing | 10^(2)", body)
		self.assertIn("-1    | 0", body)

	def test_links_references_and_terminal_controls(self):
		text, links = render.render("<!-- hidden -->[[Cat|pet]]<ref>source</ref> [[cat]] [[File:a]]\x1b[2J")
		self.assertEqual(links, ["Cat"])
		self.assertIn("pet cat", text)
		self.assertNotIn("source", text)
		self.assertNotIn("\x1b", text)
		self.assertNotIn("hidden", text)

	def test_nowiki_and_pre(self):
		text, links = render.render("<nowiki>[[literal]]</nowiki>\n<pre>\n a < b\n</pre>")
		self.assertEqual(links, [])
		self.assertIn("[[literal]]", text)
		self.assertIn("     a < b", text)
