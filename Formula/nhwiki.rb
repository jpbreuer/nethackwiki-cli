class Nhwiki < Formula
	desc "Read NetHackWiki offline and track characters in the terminal"
	homepage "https://github.com/jpbreuer/nethackwiki-cli"
	url "https://files.pythonhosted.org/packages/1a/77/fe583bf6bbccfe0dd1754386d766e41c02afe2d1b51be3ae85164a90d340/nhwiki-0.6.0.tar.gz"
	sha256 "495e7b393d1ecdbe616d09ac5d4ecd247187fadc786c35b946dcdee12cf64fb7"

	depends_on "python@3.13"

	def install
		python = Formula["python@3.13"].opt_bin/"python3.13"
		system python, "build.py"
		libexec.install "dist/nhwiki"
		(bin/"nhwiki").write <<~SH
			#!/bin/sh
			exec "#{python}" -I "#{libexec}/nhwiki" "$@"
		SH
	end

	test do
		assert_equal "nhwiki #{version}", shell_output("#{bin}/nhwiki --version").strip
		ENV["NHWIKI_DB"] = (testpath/"offline.sqlite3").to_s
		ENV["NHWIKI_STATE"] = (testpath/"runs.sqlite3").to_s
		(testpath/"sample.xml").write <<~XML
			<mediawiki>
				<siteinfo><sitename>NetHackWiki</sitename></siteinfo>
				<page><title>Test wand</title><ns>0</ns><revision>
					<text>A test item.</text>
				</revision></page>
			</mediawiki>
		XML
		system bin/"nhwiki", "update", "sample.xml"
		assert_match "A test item.", shell_output("#{bin}/nhwiki 'Test wand'")
	end
end
