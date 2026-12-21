import unittest

from nhwiki import render


class InlineTests(unittest.TestCase):
	def check_links(self, raw, expected, symbols=None):
		text, spans = render.inline(raw, symbols)
		self.assertEqual(text, render.render(raw, symbols)[0])
		self.assertEqual([(text[a:b], target) for a, b, target in spans], expected)
		last = 0
		for a, b, _ in spans:
			self.assertTrue(last <= a < b <= len(text))
			last = b
		return text

	def test_repeated_labels_and_unlinked_words(self):
		text, spans = render.inline("bat [[Frost_bat|bat]] [[Bat|bat]] [[Frost bat|bat]]")
		self.assertEqual(text, "bat bat bat bat")
		self.assertEqual(spans, [(4, 7, "Frost bat"), (8, 11, "Bat"), (12, 15, "Frost bat")])

	def test_formatting_and_section_targets(self):
		raw = "==[[Frost|Ice]]==\n* [[#Cold_resistance|here]] &amp; [[Frost#Uses|''use'' it]]."
		self.check_links(raw, [("Ice", "Frost"), ("here", "#Cold resistance"), ("use it", "Frost#Uses")])

	def test_links_from_templates_and_unicode_offsets(self):
		raw = "雪 ☃ {{msl|frost bat}} {{main|Ice#Uses|l1=Bats &amp; ice}}"
		self.check_links(raw, [("B", "frost bat"), ("Bats & ice", "Ice#Uses")], {"frost bat": "B"})

	def test_formatting_does_not_change_table_widths(self):
		raw = "{|\n!Item!!Cost\n|-\n|[[Stone|rock]] || 3\n|-\n|pebble || [[Gold|4]]\n|}"
		text = self.check_links(raw, [("rock", "Stone"), ("4", "Gold")])
		self.assertIn("rock   | 3", text)

	def test_literals_images_and_external_links_are_not_selectable(self):
		raw = """<nowiki>[[Stone]]</nowiki> [[File:a.png|thumb|[[caption]]]]
<pre>[[Stone]]</pre>
<replacecharsblock>[[map]]</replacecharsblock>
[[Category:Rock]] [https://example.org Stone] [[Wikipedia:Stone|Stone]]
<ref>[[Invisible]]</ref> [[Stone]]"""
		self.check_links(raw, [("Stone", "Stone")])

	def test_source_listing_keeps_code_literal(self):
		raw = 'Read [[Source:test.c#line1|test]].\n <span id="line1">1. /* [[literal]] */</span>'
		text, spans = render.inline_source(raw)
		self.assertEqual(text, render.render_source(raw)[0])
		self.assertIn("[[literal]]", text)
		self.assertEqual(spans, [(5, 9, "Source:test.c#line1")])
