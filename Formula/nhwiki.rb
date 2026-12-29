class Nhwiki < Formula
	desc "Read NetHackWiki offline and track characters in the terminal"
	homepage "https://github.com/jpbreuer/nethackwiki-cli"
	url "https://files.pythonhosted.org/packages/3d/f5/0e929e63420d39bdf4df0ac408dbda40b0dbd08036200c02ac12449658db/nhwiki-0.12.0.tar.gz"
	sha256 "8726eeb0185cc9512889948d02e0dc92042c93ae5f655b31dab6d0fa2c3c2294"

	depends_on "python@3.13"

	resource "wcwidth" do
		url "https://files.pythonhosted.org/packages/6c/63/53559446a878410fc5a5974feb13d31d78d752eb18aeba59c7fef1af7598/wcwidth-0.2.13.tar.gz"
		sha256 "72ea0c06399eb286d978fdedb6923a9eb47e1c486ce63e9b4e64fc18303972b5"
	end

	resource "pyte" do
		url "https://files.pythonhosted.org/packages/ab/ab/b599762933eba04de7dc5b31ae083112a6c9a9db15b01d3109ad797559d9/pyte-0.8.2.tar.gz"
		sha256 "5af970e843fa96a97149d64e170c984721f20e52227a2f57f0a54207f08f083f"
	end

	def install
		python = Formula["python@3.13"].opt_bin/"python3.13"
		# All three packages are pure Python. Stage them without fetching build tools.
		cp "nhwiki/__main__.py", "__main__.py"
		libexec.install "nhwiki", "__main__.py"
		resources.each do |r|
			r.stage do
				libexec.install r.name
				(libexec/"licenses"/r.name).install Dir["LICENSE*"]
			end
		end
		(bin/"nhwiki").write <<~SH
			#!/bin/sh
			exec "#{python}" -I "#{libexec}" "$@"
		SH
	end

	test do
		python = Formula["python@3.13"].opt_bin/"python3.13"
		system python, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import pyte, nhwiki.play", libexec
		assert_equal "nhwiki #{version}", shell_output("#{bin}/nhwiki --version").strip
		ENV["NHWIKI_DB"] = (testpath/"offline.sqlite3").to_s
		ENV["NHWIKI_STATE"] = (testpath/"runs.sqlite3").to_s
		assert_match "Base 150", shell_output("#{bin}/nhwiki price wand 200 12")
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
