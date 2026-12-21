"""Exercise imports without contacting the wiki."""

import gzip
import io
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from nhwiki import store, templates
from nhwiki.update import DUMP_URL, update

DUMP = b"""<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/">
<siteinfo><sitename>NetHackWiki</sitename></siteinfo>
<page><title>Fake wand</title><ns>0</ns><revision>
	<id>7</id><timestamp>2025-04-12T00:00:00Z</timestamp><text>==Usage==
A test item.</text></revision></page>
<page><title>Alias</title><ns>0</ns><redirect title="Fake wand"/><revision>
	<id>6</id><timestamp>2024-04-12T00:00:00Z</timestamp>
	<text>#REDIRECT [[fake_wand#Usage]]</text></revision></page>
<page><title>Talk:Alias</title><ns>1</ns><revision>
	<timestamp>2026-04-12T00:00:00Z</timestamp><text>Skip this.</text></revision></page>
<page><title>Template:Example</title><ns>10</ns><revision><text>Test.</text></revision></page>
</mediawiki>"""


class ImportTests(unittest.TestCase):
	def setUp(self):
		temp = TemporaryDirectory()
		self.addCleanup(temp.cleanup)
		self.base = Path(temp.name)
		self.source = self.base / "sample.xml"
		self.source.write_bytes(DUMP)
		self.path = self.base / "data" / "wiki.db"

	def run_update(self):
		return update(self.path, self.source, progress=lambda message: None)

	def test_local_dump_uses_no_network_and_keeps_redirect_section(self):
		with patch("urllib.request.urlopen", side_effect=AssertionError("Unexpected download")), \
				patch.object(templates, "collect_symbol", wraps=templates.collect_symbol) as collect:
			info = self.run_update()
		self.assertEqual(info["articles"], "1")
		self.assertEqual(info["redirects"], "1")
		self.assertEqual(info["latest"], "2025-04-12T00:00:00Z")
		self.assertEqual(info["source"], "sample.xml")
		with closing(store.connect(self.path)) as db:
			page, _, _, section = store.lookup(db, "Alias")
		self.assertEqual((page["title"], section), ("Fake wand", "Usage"))
		self.assertEqual(collect.call_args.args[1:], ("Template:Example", "Test."))

	def test_gzip_detection_and_replacement(self):
		self.run_update()
		self.source.write_bytes(gzip.compress(DUMP.replace(b"2025-", b"2026-")))
		info = self.run_update()
		self.assertEqual(info["latest"], "2026-04-12T00:00:00Z")

	def test_default_download(self):
		response = io.BytesIO(gzip.compress(DUMP))
		with patch("urllib.request.urlopen", return_value=response) as fetch:
			info = update(self.path, progress=lambda message: None)
		self.assertEqual(fetch.call_args.args[0].full_url, DUMP_URL)
		self.assertTrue(response.closed)
		self.assertEqual(info["source"], DUMP_URL)

	def test_invalid_dumps_preserve_old_database_and_remove_temporary_files(self):
		self.run_update()
		before = self.path.read_bytes()
		for data in (
			b"", b"<html/>", b"<mediawiki/>", DUMP[:-20],
			DUMP.replace(b"NetHackWiki", b"OtherWiki"),
			DUMP.replace(b"<ns>0", b"<ns>1"),
			DUMP.replace(b"<revision>", b"<revision/><revision>", 1),
			gzip.compress(DUMP)[:-3],
		):
			with self.subTest(data=data[:20]):
				self.source.write_bytes(data)
				with self.assertRaises(ValueError):
					self.run_update()
				self.assertEqual(self.path.read_bytes(), before)
				self.assertEqual(list(self.path.parent.iterdir()), [self.path])

	def test_interrupt_during_indexing(self):
		with patch.object(store, "finish", side_effect=KeyboardInterrupt):
			with self.assertRaises(KeyboardInterrupt):
				self.run_update()
		self.assertEqual(list(self.path.parent.iterdir()), [])

	def test_unrelated_file_is_not_replaced(self):
		self.path.parent.mkdir()
		self.path.write_bytes(b"unrelated data")
		with self.assertRaises((ValueError, sqlite3.DatabaseError)):
			self.run_update()
		self.assertEqual(self.path.read_bytes(), b"unrelated data")

	def test_file_created_during_import_is_not_replaced(self):
		def create_other_file(message):
			self.path.write_bytes(b"new file")

		with self.assertRaisesRegex(ValueError, "destination changed"):
			update(self.path, self.source, progress=create_other_file)
		self.assertEqual(self.path.read_bytes(), b"new file")
