# nhwiki

Search and read [NetHackWiki](https://nethackwiki.com/) from a terminal, even
when you're offline. Download the wiki once, then look up a monster, check a
price, or open a Sokoban map while you play. The wiki contains spoilers.

```console
$ nhwiki --brief BoH
Bag of holding
──────────────
Appearance bag
Base price 100 zm  ·  Weight 15  ·  Material cloth
…
```

## Get started

You need Python 3.9 or later with SQLite full-text search (FTS5).
The reader uses the Python standard library.

```sh
git clone https://github.com/jpbreuer/nethackwiki-cli.git
cd nethackwiki-cli
python3 -m nhwiki update
python3 -m nhwiki --brief cockatrice
```

To install a single command on macOS or Linux, build the executable and put it
in a directory on your shell's search path.

```sh
python3 build.py
mkdir -p "$HOME/.local/bin"
install -m 755 dist/nhwiki "$HOME/.local/bin/nhwiki"
export PATH="$HOME/.local/bin:$PATH"
nhwiki info
```

If your shell doesn't already include `~/.local/bin`, add the export line to
your shell profile for future sessions. You can also install the project with
`pipx install .` or `python3 -m pip install .` in a virtual environment.
All of these commands use the same local wiki by default.

## Browse interactively

Start with `nhwiki -i` or `nhwiki interactive`. You can also open an article
directly with `nhwiki -i BoH`. The reader underlines links, highlights the
current one and shows its destination above the prompt.

**Press ? at an empty prompt or F1 at any time for help.** Use ←/→ to
browse topics or press 1–6 to choose one. The menu covers article search,
links, wiki search, shell commands and offline data. Use ↑/↓ to scroll.
Esc returns to the same screen, even if you were partway through typing.
In your shell, `nhwiki help` and `nhwiki --help` work without a database.

| Key | Action when the prompt is empty |
| --- | --- |
| / | Type text to find in the open article, then press Enter. |
| n / N | Jump to the next or previous match while a find is active. |
| ? or F1 | Open the help menu. F1 also works while editing. |
| ↓ / ↑ | Select the next or previous link in reading order. |
| Enter or → | Follow the selected link, result or menu item. |
| ← or Backspace | Go back to the same text and selection. |
| Tab / Shift-Tab | Move to the next or previous link. |
| Space or Page Down / Page Up | Scroll by a screen. |
| Home / End | Jump to the top or bottom. |
| Esc | Dismiss help, cancel typing or clear search highlights. |
| Ctrl+D | Quit. |

For example, run `nhwiki -i BoH` and press ↓ twice to highlight “magical”.
Enter opens *Magical item*. Press ← to return to the same word in *Bag of
holding*. On screens without a link, Enter moves down a screen.

You can still type commands directly. While editing, ← and → move the
cursor and Enter runs the command.

### Find text on the page

Open `nhwiki -i BoH`, type `/explosion` and press Enter. The reader
highlights matches and shows your position, such as “Match 1 of 19”.
Press `n` or `N` without Enter. Both directions wrap at the ends.
The search starts at the top of the current screen, ignores case and
treats punctuation literally. A phrase can span multiple lines.

If you opened a section, the search covers that section and its subsections.
Follow a link and come back to resume the same search. Press Esc at an empty
prompt to clear it. While searching, use `open newt` for titles starting
with n. Use `search explosion` to search the **whole wiki** from any page.

### Search the wiki and follow links

Try this sequence at the `nhwiki>` prompt. Enter one line at a time.

```text
search lizard stoning
1
links cockatrice
1
back
back
```

The first number opens a search result. The second opens the first link
whose title contains “cockatrice”. The first `back` returns to your place
in the article. The next returns to your search results.

| At the prompt | Action |
| --- | --- |
| `search WORDS` | Search the whole wiki. Outside an article, `/WORDS` also works. |
| `/TEXT` or `find TEXT` | Find text in the open article or section. |
| `clear` | Remove search highlights. |
| `titles TEXT` | Find a partial title or abbreviation. |
| `bag of holding` or `open BoH` | Open a page. No shell quotes are needed. |
| `links` or `links dragon` | List links from the article, optionally filtered by title. |
| `1`, `2`, … | Follow a number on screen. Use `open 1` for the actual title “1”. |
| `sections` or `section Strategy` | Choose a heading or jump to it by name. |
| `next`, `prev` | Read the next or previous screen. |
| `back` or `b`, `forward` | Retrace your steps. Back also closes an open menu. |
| `show`, `help`, `q` | Redraw the screen, show commands, or quit. |

Use `links` to see the numbered list of distinct links across the article.
Filtered lists have their own numbers. The position beside a highlighted
link counts occurrences in the displayed text, including repeated links.
A link that wraps onto another line still takes one keypress to move past.

Use `nhwiki -i --plain` for the line prompt with numbered shortcuts.
In this mode, type `/TEXT`, `n`, `N`, `clear` or `help` and press Enter
after each command. The reader also uses this prompt for pipes and
terminals without cursor support or Python's `curses` module. Old databases
work offline. Their next `nhwiki update` saves monster symbols for
full-screen browsing. Until then, you may see names in place of symbols.

Interactive sessions stay offline and keep navigation history in memory.
Use `nhwiki -i -n 30` for up to 30 results per search instead of 10.

## Find an answer

| Question | Command |
| --- | --- |
| What does this monster resist? | `nhwiki -b floating eye` |
| What makes a bag explode? | `nhwiki bag of holding -s Explosion` |
| How can I stop turning to stone? | `nhwiki stoning -s 'Curing delayed stoning'` |
| Which article mentions both words? | `nhwiki search lizard stoning -n 5` |
| Which wands start with “w”? | `nhwiki titles 'wand of w'` |
| Where is the Sokoban solution? | `nhwiki 'Sokoban Level 1a'` |
| What does a symbol or command mean? | `nhwiki '?'` or `nhwiki '#pray'` |
| What headings and links are available? | `nhwiki --sections wish` or `nhwiki --links wish` |
| What does the wiki source say? | `nhwiki --raw Magicbane` |
| What code is on line 155? | `nhwiki 'hack.c#line155'` |

Titles ignore case and accept underscores for spaces. Redirects such as
`GDSM` and `AC` work directly. An unknown title produces suggestions when
possible. Use `nhwiki show search` to read the article named “Search”.
Use single quotes around symbols to protect them from your shell.

Section lookup accepts a heading or a link such as
`nhwiki 'Wand of wishing#Charging'`. It includes subsections. If a redirect
points to an old heading, the reader warns you and opens the full article.

Outside interactive mode, long output opens in `less` when available. Use the arrow keys to scroll
sideways through wide tables, `/` to find text and `q` to quit. Use
`--no-pager` to print directly. Piped output skips the pager automatically.

## Take it offline

Only `nhwiki update` without a file contacts the network. It downloads the
[official current-pages export](https://archive.alt.org/nethackwiki/nethackwiki_current.xml.gz)
listed on [NetHackWiki's download page](https://nethackwiki.com/wiki/NetHackWiki:Download).
Run it again when you want newer articles. A failed or interrupted import
leaves the previous database in place.

The December 18, 2026 snapshot was about 73 MiB compressed and used about
138 MiB on disk. Updates temporarily require room for another copy. Check
the size, location, latest edit and import time with `nhwiki info`.

For a machine without internet access, copy the executable and the
current-pages export onto it. Install Python if necessary, then run

```sh
nhwiki update /path/to/nethackwiki_current.xml.gz
```

An uncompressed XML file also works. You can instead copy an already built
database and use `nhwiki --db /path/to/wiki.sqlite3 info`. By default the
database lives in `$XDG_DATA_HOME/nhwiki/wiki.sqlite3`, falling back to
`~/.local/share/nhwiki/wiki.sqlite3`. Set `NHWIKI_DB` to choose a different
file for all commands. The `--db` option takes precedence.

## What’s included

- Full-text search covers article titles and readable article text. The
	query matches all words. Use `titles` for partial names, aliases and
	NetHack source filenames. Source listings open by name or line number.
- The reader formats common monster and item stats, lists, tables, links,
	and text maps. Complex templates, images, colors and some references
	are omitted or simplified. Use `--raw` for the saved wiki markup.
- User pages, discussions, forums and revision histories are excluded.
	A redirect outside the snapshot reports its missing target.
- The wiki covers multiple versions and variants of NetHack. Check the
	article context when a rule depends on your game version.

## Scripting and tests

Use `--json` for structured output. For example,
`nhwiki --json --brief BoH` returns the resolved title, text, revision,
timestamp and attribution. A search returns a list of titles and snippets.
Progress and errors go to standard error. Exit codes are 0 for success, 1 for
a missing result or runtime error, and 2 for incorrect usage.

Run `python3 -m unittest discover -v` from the repository root. Tests use
invented sample pages and require no wiki download.

## Credits

This independent reader converts wiki markup to plain text on your device.
The repository contains no wiki dump or database. Article text is by
NetHackWiki contributors. The URL in the reader leads to the original
page and its history. Most articles use
[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
Game source listings, quotations and some other material have separate
terms. See [NetHackWiki's copyright information](https://nethackwiki.com/wiki/NetHackWiki:Copyrights)
before redistributing content.
