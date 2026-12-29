# nhwiki

Search and read [NetHackWiki](https://nethackwiki.com/) from a terminal, even
when you're offline. Download the wiki once, then look up a monster, check a
price, or open a Sokoban map while you play. Keep bookmarks, notes and a
customizable ascension kit and intrinsics checklist for each character. The wiki contains spoilers.

### Identify an item by price

Run `nhwiki price wand 200 12` for one wand offered at 200 gold with
Charisma 12. Inside the reader type `price wand 200 12`. Both a base of
150 with a surcharge and a base of 200 fit. Type `price wand` for the
table, `price potion 10 sell` for a sale or `price quiz` to practice.
Run `nhwiki price` for the full options. Use `nhwiki show "Price identification"`
for the wiki article. These calculations use NetHack 5.0.0 rules offline.

![NetHack and nhwiki side by side in iTerm2. Search a bag of holding article, follow a link, save a bookmark and add a character note.](https://raw.githubusercontent.com/jpbreuer/nethackwiki-cli/main/docs/nhwiki-demo.gif)

The demo shows `nhwiki play --custom-layout` on the left. Installing `nhwiki` adds
the reader on the right and leaves your game settings alone.

```console
$ nhwiki --brief BoH
Bag of holding
──────────────
Appearance bag
Base price 100 zm  ·  Weight 15  ·  Material cloth
…
```

## Install

Install [nhwiki from PyPI](https://pypi.org/project/nhwiki/), download the wiki
once and open the reader.

```sh
pip install nhwiki
nhwiki update
nhwiki -i
```

Use Python 3.9 or later with SQLite full-text search (FTS5).
The reader uses only the standard library. For optional [live tracking](#optional-live-game-view)
on macOS or Linux, install with `pip install -U 'nhwiki[live]'` instead.
**Tracking is manual by default.** Run `nhwiki play` for the game and
[manual tracker](#manual-tracking). Only `nhwiki play --live` enables
automatic tracking. Installing the live extra alone never enables observation.

If your Python is managed by your operating system, use a virtual environment,
`pipx install nhwiki`, or Homebrew.

### Homebrew on macOS or Linux

The second command lets Homebrew load the [nhwiki formula](https://github.com/jpbreuer/nethackwiki-cli/blob/main/Formula/nhwiki.rb).
Skip it on versions before [Homebrew 6](https://docs.brew.sh/Tap-Trust).

```sh
brew tap jpbreuer/nhwiki https://github.com/jpbreuer/nethackwiki-cli.git
brew trust --formula jpbreuer/nhwiki/nhwiki
brew install nhwiki
```

Homebrew includes live tracking. NetHack itself is a separate install.
On your first install, run `nhwiki update` to download and index the wiki.

### Reading offline

Start the reader
with `nhwiki -i` even when you're offline. Press **?** for help or try
`nhwiki --brief cockatrice` from the shell. If you already have a local wiki,
you can skip the download. All installation methods use the same local wiki
and character files by default.

To upgrade, use `python3 -m pip install --upgrade nhwiki`, `pipx upgrade nhwiki`
or `brew upgrade nhwiki` with the method you chose. If you installed a previous
checkout as `nethackwiki-cli`, uninstall that package with the same package
manager before installing `nhwiki`. Removing the app leaves your data in place.

### Other ways to install

Download the standalone `nhwiki` file from the
[latest release](https://github.com/jpbreuer/nethackwiki-cli/releases/latest).
On macOS or Linux, run `chmod +x nhwiki` and then `./nhwiki --help`. It uses
the `python3` on your path. For offline pip installs, copy the release's
`.whl` file to the other machine and run `python3 -m pip install --no-index`
followed by its filename. See [Take it offline](#take-it-offline) for the wiki data.

To run from source or build your own standalone copy, use the following commands.

```sh
git clone https://github.com/jpbreuer/nethackwiki-cli.git
cd nethackwiki-cli
python3 -m nhwiki --help
python3 build.py
./dist/nhwiki --version
```

## Browse interactively

Start with `nhwiki -i` or `nhwiki interactive`. You can also open an article
directly with `nhwiki -i BoH`. The reader underlines links, highlights the
current one and shows its destination above the prompt.

**Press ? at an empty prompt or F1 at any time for help.** Use ←/→ to
browse topics or press 1–9 to choose one. Topics 7–9 cover characters,
bookmarks, notes and intrinsics. Use ↑/↓ to scroll.
Esc returns to the same screen, even if you were partway through typing.
In your shell, `nhwiki help` and `nhwiki --help` work without a database.

| Key | Action when the prompt is empty |
| --- | --- |
| / | Type text to find in the open article, then press Enter. |
| n / N | Jump to the next or previous match while a find is active. |
| ? or F1 | Open the help menu. F1 also works while editing. |
| Ctrl+B | Bookmark the open article or section for this character. |
| Ctrl+L | List this character's bookmarks. |
| Ctrl+R | Open the character tracker. |
| F2 or Ctrl+T | Open the tracker, or the dashboard in live mode. |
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

## Keep track of a run

You start as **Hero**. To keep separate runs, give each character a name.
At the `nhwiki>` prompt, try these commands one line at a time.

```text
new Ada
open BoH
bookmark
note Stash by the up stairs on Dlvl 4
intrinsic fire on
protection 3
prayer 840
tracker
```

Quit and reopen `nhwiki -i`. **Ctrl+L** lists Ada's bookmarks. Select
*Bag of holding* with ↑/↓ and press Enter to open it. **Ctrl+R** opens
the tracker. The same lists work in `--plain` mode by typing `bookmarks`
or `tracker` and entering a number. While a find is active, press Esc
before typing commands that start with n, such as `note` or `new`.
To read a wiki page that shares a name with a command, use `open` before
the title, for example `open Intrinsic speed` or `open New moon`.
In your shell, use `nhwiki show New moon`.

### Save and reopen pages

Press **Ctrl+B** or type `bookmark` while reading an article or section.
A ★ next to the title marks a saved page. You can also save a page by
name, such as `bookmark BoH#Explosion`.
Saving `BoH` and `Bag of holding` gives you one bookmark. A section
of that page gets its own bookmark. Run `nhwiki -i bookmarks` to open
that list directly when you start the reader.
Use `bookmarks` to see the numbers, `bookmarks 2` to open the second
bookmark and `unbookmark 2` to remove it. To remove the page you're
reading, type `unbookmark`.

### Record notes and intrinsics

Like the [web tracker](https://jpbreuer.com/games/nethack/), nhwiki lets
you record changes by hand. It saves your entries locally. The optional live view below shows
gear separately. There is no browser sync.

| At the prompt | Action |
| --- | --- |
| `note TEXT` | Add a note. |
| `notes` | List numbered notes for this character. |
| `notes edit 1 Stash on Dlvl 5` | Replace the first note. |
| `notes delete 1` | Delete the first note. |
| `intrinsics` | Select one of 36 properties with ↑/↓ and press Enter to check or uncheck it. A number also works. |
| `intrinsic fire` | Toggle fire resistance. Use the full name or enough letters to identify it. |
| `intrinsic fire on`, `intrinsic fire off` | Set or clear a check mark explicitly. |
| `protection 3`, `protection clear` | Set or clear the protection bonus. |
| `prayer 840`, `prayer clear` | Set or clear the last prayer turn. |

The list includes gear properties like [magic resistance](https://nethackwiki.com/wiki/Magic_resistance)
and reflection alongside innate or acquired intrinsics. Type `intrinsic mr on`
to check magic resistance. This is a personal checklist, not proof of its source.

### Plan your ascension kit

Open `nhwiki -i kit` or press Ctrl+R and select Ascension kit. The starter
plan has 20 goals inspired by [NetHackWiki’s ascension kit guide](https://nethackwiki.com/wiki/Ascension_kit).
Each row lists alternatives. One suitable item is enough. Select a row with
↑/↓ and press Enter to check it. Press → to choose an item, Enter to read
its article and ← twice to return to that row. In plain mode type the row
number to toggle it or `kit open 2` to list its articles.

Type `kit help` for all edits. For example, in the reader you can use

```text
kit add Backup | Wand of wishing | Magic marker
kit rename 2 Light
kit append 2 Candle
kit edit 2 1 Magic lamp
kit drop 2 2
kit save Wizard
```

The first number is the row. The second number in `edit` and `drop` is the
option, counting from 1. Use wiki titles as option names. `kit remove 2`
deletes a row. Use `kit replace Wizard` to update a saved plan or
`kit forget Wizard` to delete it. Type `kits` and select a saved plan
or use `kit use Wizard`. Loading a plan or using `kit default` replaces
your current list and clears its checks. The interactive reader asks before
replacing an edited kit. Shell commands apply immediately.
Each character keeps separate rows and checks. Named plans are shared
across characters and survive a reset. They contain no progress.

### Manual tracking

Run `nhwiki -i tracker` alongside a game you start yourself.
On macOS or Linux, `nhwiki play` can open that tracker in a
split. Manual mode never creates or reads live files. The optional
custom layout processes terminal output only to draw the game. Use
`nhwiki play --native` to run NetHack directly without a renderer. F2 opens the manual tracker. The `live on`
command is disabled for this session.

Choose Intrinsics or Ascension kit and press Enter to toggle a row.
Try `note stash on Dlvl 4`, `intrinsic fire on`, `prayer 850` or
`protection 2`. Your existing character records are preserved. Use
`new NAME` for a fresh record. Close any earlier live session separately.

To block even explicit requests for live tracking in this shell, run
`export NHWIKI_MANUAL=1`. Run `unset NHWIKI_MANUAL` to restore the
usual behavior for future launches. For a single command, try
`nhwiki --manual intrinsics`.

### Optional live game view

Use the optional launcher on macOS or Linux with a separately installed
terminal version of NetHack. For pip, install the live extra in a virtual environment.
Homebrew users can skip the pip command. The standalone download includes
the reader and manual checklists. Use pip or Homebrew for live tracking.

```sh
python3 -m pip install -U 'nhwiki[live]'
nhwiki play --live
```

If the dashboard did not open, run `nhwiki --live -i dashboard` in another terminal. The **Live** indicator shows the
connection. Type `live` for stats and equipment, `kit` for carried items,
or `intrinsics` for likely equipment effects. The full-screen reader
checks for changes every 0.75 seconds. In plain mode reopen the panel.
Only a reader started with `--live` can connect. Use `live off` to disconnect this reader and `live on` to reconnect.
Launching NetHack normally skips the companion.

By default both commands use your current nhwiki character. To select a
different tracker profile before starting the reader, run
`nhwiki play --live --character Ada`. This label does not rename your NetHack
character. An already open reader can switch with `character Ada`.
Use one game per profile. Pass options to the game after `--`, for
example `nhwiki play --live -- -u Ada`.

### Dashboard splits

`nhwiki play` tries to keep the game focused on the left and open the
manual tracker on the right. With `--live` the dashboard opens instead. Start with at least 112 columns. Wider panes
help NetHack show full item names. If NetHack cuts off the worn or
wielded label, the dashboard may miss that equipment.

- **tmux** takes priority inside an existing session. From another
  terminal, use `nhwiki play --split tmux` to start a new session.
  Close the dashboard with `q` and Enter when finished.
- **iTerm2** uses AppleScript and may ask for macOS Automation access.
- **Kitty** needs remote control already enabled and the splits layout.
- **WezTerm** needs the `wezterm` command on PATH.

You can select `--split auto`, `tmux`, `iterm2`, `kitty` or `wezterm`.
In other terminals, nhwiki offers tmux if installed. If no split opens,
run `nhwiki -i tracker` or `nhwiki --live -i dashboard` separately. Use `--no-split` or set
`NHWIKI_SPLIT=0` to skip automatic splitting.

### Optional game layout

NetHack keeps its usual layout by default. Try `nhwiki play --custom-layout`
with an English curses build for messages and equipped items above the
dungeon, a vertical inventory and plain ASCII walls. Allow at least 104
game columns for the sidebar. Ctrl+] toggles the map view and Page Up
and Page Down scroll overflowing items. The layout sets options for that
game only. If NETHACKOPTIONS points to a file, use `--native` instead.
The live extra supports text maps. For a scaled map in iTerm2 on macOS
install `pip install -U 'nhwiki[layout]'` with Pillow and use Menlo.

Layout and tracking are independent. Add `--live` only if you want
automatic tracking. To prefer the bundled layout, create an empty file
at `~/.config/nhwiki/custom-layout`. In iTerm2 outside tmux and screen,
nhwiki gives priority to an existing
`~/.local/lib/nhwiki/iterm-layout` launcher. Use `--native` to bypass it
or `--custom-layout` to choose the bundled version. Both work with
`--no-split` or a selected split.

### How tracking works

With `--live` the launcher runs the nethack executable on PATH, bypassing shell aliases.
It forwards your terminal input, game output and resize events without
editing your config or sending game commands. It parses a copy of the
game’s terminal output in memory. A private file under
`~/.local/share/nhwiki/live/` holds the latest status, visible items,
equipment, connection details, grouped map symbols and colors, up to five
recent container views and up to 80 recognized events. The reader saves
deduplicated tracker entries in this character’s local database. No raw
messages are logged. Recent encounter names expire with the live session. Disconnecting the reader leaves this
file active until the game exits. An abnormal exit can leave a stale file.
There is no screen recording, keystroke log, save parsing or network access
by the launcher.

The live tracker reads the English welcome or restore message and your
experience level. Type `live` to check your race and role. If missing, try
Ctrl+X in the game to display attributes. In `intrinsics`, **+** shows
expected abilities and their sources. **x** is a manual check. Level drain
can remove automatic markers without changing your checks. With no visible
level, only starting grants are inferred. These are standard NetHack 5.0
and 3.6 rules, including Knight jumping. They cannot confirm temporary
suppression, polymorph effects or properties gained from food. If the
version is unknown, only shared grants appear.

### Starting another live run

When nhwiki recognizes a final death report or a confirmed quit, it moves
the character record to **Characters** under a name like `Hero (run 1)`.
The original profile starts clean with the same unchecked kit and prayer
interval. Old notes, bookmarks, meals and checks stay in the archive.
If the final screen was missed, a new character greeting can also trigger
this change. Saving and restoring a game keeps the same record.
Manual tracking still uses `new NAME` or `reset`.

### Live dashboard

Start `nhwiki play --live` and look for the dashboard on the right. In the
full-screen reader press F2 or Ctrl+T. The dashboard refreshes while idle.
Choose a row with ↑/↓ and Enter, then press ← to return. MR and Refl are
magic resistance and reflection. A question mark means no known source.
In plain mode type `dashboard` again to refresh.

- **Branch** — Use `#overview` or Ctrl+X in NetHack to refresh the branch. Some
  transitions are silent. A ~ marks the last inferred branch, which can
  be stale. `dungeon branch Mines` overrides it until `dungeon branch clear`.
- **Conduct** — Check marks a possible violation inferred from an action,
  including meals, hits, kills, reading and apparent wish results. A hit
  alone does not establish a weapon was wielded. Review `#conduct` in game.
- **Monsters** — `monsters` matches visible glyphs and terminal colors
  to possible species using the standard NetHack 5.0.0 monster and symbol
  tables. Enter opens a matching article. Colors, pets, polymorph, custom
  symbols, hallucination and objects can mislead. No coordinates are stored.
- **Containers** — Apply a bag, choose Look inside (:) and pause briefly.
  `bags` remembers the visible contents per character, including a turn
  number if available. Same-named containers share an entry. Each view
  replaces that entry, so a multi-page menu may be incomplete. Use
  `bags forget sack` to clear one. Remembered items do not count as worn
  or automatically check off kit rows.

### Live companion panels

Press Ctrl+R and select a panel or type its command. Keep the reader open
while you play. Only visible English messages are recognized. Repeated,
obscured or fast messages can be missed. These are clues, not a game audit.
Turn on `OPTIONS=time` in NetHack to see turn numbers.

| Command | Use |
| --- | --- |
| `meals` | View tastes, finished corpses and likely intrinsic gains or losses. A message can have other causes. Use `meals clear Fire resistance` to dismiss a marker. Manual checks stay separate. |
| `abilities` | See race and role grants and the next experience level that adds one. |
| `gear` | Check which equipped items are the only known sources of properties before taking them off. |
| `prayers` | Compare the last visible prayer completion with the current turn. Change the 1,000-turn reminder with `prayers interval 1200`. Use `prayer 840` to correct a turn. This interval is a reminder, never a guarantee. |
| `dungeon` | Set `dungeon branch Mines` if the status only says Dlvl. Use `dungeon add altar` or `dungeon add Mines 4 &#124; stash`. Use `dungeon branch clear` when you leave. |
| `genocides` | Track visible wipeouts against `genocides plan master lich`. Correct with `genocides add NAME` or `genocides remove NAME`. |
| `conducts` | Open #conduct in NetHack. Listed conducts are observations at a turn. Missing entries do not prove a violation. Correct with `conducts broken Vegan`, `conducts kept Vegan` or `conducts clear Vegan`. |
| `nearby` | Choose a recent monster, ground item or inventory item with ↑/↓ and Enter. Press ← to return. Only matching local titles and aliases appear. Use `monsters` for possible glyph matches. |

For best results use the English curses interface with horizontal stats
and a permanent right inventory (`OPTIONS=perm_invent`). Widen the pane
if names or equipment markers are cut off. Without that panel you may
see only stats. Unrecognized layouts retain manual tracking. Menus can
temporarily obscure updates. The launcher does not open inventory for you.

A **+** marks an observed item or likely source of an effect. An **x** is a
manual check. Gear removal never changes manual checks. The kit counts carried
items even when unworn. It cannot tell whether an item is usable or charged.
Unknown items, named items, contents of bags and hidden effects may be missed.
Use manual checks for innate or acquired properties and anything uncertain.

### Switch characters or start over

Use `characters` to pick a saved character, or `character Ada` to switch
by name. If Ada doesn't exist yet, `character Ada` creates a new run.
Use `new Bea` to start a separate run. It requires an unused name and
keeps Ada's data.
The last character you chose opens the next time you run nhwiki.
If you have two readers open, switching characters in one leaves the
other on its original character.

**To erase the active run**, type `reset`. Check the name before typing
`yes` and pressing Enter. Type `no` to cancel, or press Esc in the
full-screen reader. Use `reset Cleo` to give the cleared run an unused name.
Reset removes that run's bookmarks, notes, check marks, protection bonus
and last prayer turn. Other characters and the wiki stay intact.

### Use the tracker from your shell

Prefix a command with `nhwiki`. Supply a title when saving a bookmark
and a number when removing one. A shell reset requires `--yes`.

```sh
nhwiki bookmark 'BoH#Explosion'
nhwiki bookmarks
nhwiki bookmarks 1
nhwiki note 'Shop on Dlvl 7'
nhwiki --json tracker
```

All characters share one local file beside the wiki. Its name is the
wiki filename with `.runs.sqlite3` appended, usually
`~/.local/share/nhwiki/wiki.sqlite3.runs.sqlite3`. A wiki update leaves
this file alone. Set `NHWIKI_STATE` to a separate file path to use the
same characters with different wiki copies.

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

The monster index groups species by symbol and color using the
[NetHack 5.0.0 source tables](https://github.com/NetHack/NetHack/tree/NetHack-5.0.0_Released/include).
The original monster data credits Stichting Mathematisch Centrum, Amsterdam
(1985) and Michael Allison (2006). See the [NetHack license](https://github.com/NetHack/NetHack/blob/NetHack-5.0.0_Released/dat/license).

This independent reader converts wiki markup to plain text on your device.
The repository contains no wiki dump or database. Article text is by
NetHackWiki contributors. The URL in the reader leads to the original
page and its history. Most articles use
[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
Game source listings, quotations and some other material have separate
terms. See [NetHackWiki's copyright information](https://nethackwiki.com/wiki/NetHackWiki:Copyrights)
before redistributing content.
