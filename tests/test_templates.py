import unittest

from nhwiki.templates import collect_symbol, expand


class TemplateTests(unittest.TestCase):
	def test_stats_preserve_attack_links_and_zero_values(self):
		raw = """{{monster
			|level=2|AC=-1|MR=0
			|attacks=[[Bite attack|Bite]] 1d6 {{refsrc|test.c|100}}
			|resistances conveyed=[[Cold resistance]] ({{frac|5}})
			|attributes={{attributes|a test monster|fly=1}}
		}}"""
		body = expand(raw)
		self.assertIn("AC -1", body)
		self.assertIn("MR 0", body)
		self.assertIn("[[Bite attack|Bite]] 1d6", body)
		self.assertIn("[[Cold resistance]] (1/5)", body)
		self.assertNotIn("test.c", body)
		self.assertNotIn("{{", body)

	def test_item_stats(self):
		raw = "{{artifact weapon|cost=50|smalldmg=2d4|whenwielded=<ul><li>speed</li><li>luck</li></ul>}}"
		body = expand(raw)
		self.assertIn("Base price 50 zm", body)
		self.assertIn("Damage vs. small 2d4", body)
		self.assertIn("When wielded — speed, luck", body)

	def test_item_link_labels(self):
		self.assertEqual(expand("{{wand of|wishing}}"), "[[wand of wishing|wishing]]")
		self.assertEqual(expand("{{+ of|sleep}}"), "[[spellbook of sleep|sleep]]")
		self.assertEqual(expand("{{? of|earth|or=1|fire}}"), "[[scroll of earth|earth]] or [[scroll of fire|fire]]")
		self.assertEqual(expand("{{of|amulet|ESP}}"), "[[amulet of ESP|ESP]]")
		self.assertEqual(expand("{{main|Thing#Usage|l1=Using things}}"), "See [[Thing#Usage|Using things]]")

	def test_symbols_from_dump(self):
		symbols = {}
		collect_symbol(symbols, "Template:Monsym/frost bat", "{{blue|B}}<noinclude>metadata</noinclude>")
		collect_symbol(symbols, "Template:Monsym/bat", "#REDIRECT [[Template:Monsym/frost bat]]")
		collect_symbol(symbols, "Template:Monsym/bat (alt)", "{{gray|b}}")
		collect_symbol(symbols, "Template:Monclasslink", "|B=bat or bird\n|b=blob")
		self.assertEqual(expand("{{monsym|Frost_bat}}", symbols), "B")
		self.assertEqual(expand("{{monsymlink|bat}}", symbols), "B [[frost bat|bat]]")
		self.assertEqual(expand("{{msl|bat|variant=alt}}", symbols), "[[bat (alt)|b]]")
		self.assertEqual(expand("{{mcsl|B}}", symbols), "[[bat or bird|B]]")
		self.assertEqual(expand("{{monsymlink|newt}}"), "[[newt]]")

	def test_nested_templates(self):
		raw = "{{upcoming|4.1|Press {{kbd|ctrl|x}} near [[Bat|bats]].}}"
		self.assertEqual(expand(raw), "Version note (4.1) — Press ctrl+x near [[Bat|bats]].")
		self.assertEqual(expand("{{message|Hi!|{{unknown|Welcome}}}}"), "“Hi!” — Welcome")
		self.assertEqual(expand("{{red|1==}}"), "=")
		self.assertEqual(expand("{{yes}} {{no|Never}}"), "Yes Never")
		self.assertEqual(expand("{{encyclopedia|quote=Hello|author=A}}"), "Hello\nA")

	def test_arithmetic(self):
		self.assertEqual(expand("{{frac|2}} {{sfrac|3|4}} {{frac|5|1|4}}"), "1/2 3/4 5 1/4")
		self.assertEqual(expand("{{davg|2|6|1|4|bonus=1}}"), "10.5")
		self.assertEqual(expand("{{rn1|10|2}}"), "2–11")
		self.assertEqual(expand("{{rn1|5|n}}"), "rn1(5, n)")

	def test_literal_blocks_and_incomplete_templates(self):
		raw = "<nowiki>{{red|x}}</nowiki><replacecharsblock>|={{white|!}}</replacecharsblock>"
		self.assertEqual(expand("{{gray|" + raw + "}}"), raw)
		self.assertEqual(expand("{{missing|end\n{{frac|4}}"), "{{missing|end\n1/4")
		self.assertEqual(expand("{{" * 5000), "{{" * 5000)
