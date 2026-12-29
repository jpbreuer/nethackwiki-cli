"""Offline help for the full screen, line prompt and shell."""

CLI_HELP = """\
  nhwiki price wand 200 12 Find matches for 200 gold at Charisma 12
  nhwiki price             See price tables, examples and practice options
  nhwiki update [FILE]     Download the wiki or import XML or XML.gz
  nhwiki play              Run NetHack beside a manual tracker
  nhwiki play --live       Opt into game observation and the dashboard
  nhwiki -i tracker        Check items yourself (default)
  nhwiki play --split tmux Open the tracker alongside NetHack
  nhwiki play --no-split   Keep the game in one pane
  nhwiki play --custom-layout  Use the layout without live tracking
  nhwiki play --native     Use NetHack's own layout
  nhwiki info              Check the local copy and its location
  nhwiki -i [TITLE]        Start browsing with optional article TITLE
  nhwiki TITLE ...         Read an article and follow redirects
  nhwiki search WORDS ...  Find articles containing all the words
  nhwiki titles TEXT ...   Find partial titles and aliases

Try nhwiki -i BoH to open Bag of holding. Press F1 or ? for help.
  ↑/↓ select a link       Enter opens it and ← goes back
  /explosion then Enter   Find here, then n for next or N for previous
  search lizard stoning   Search the whole wiki from any article
  Ctrl+B saves a page     Ctrl+L lists bookmarks, Ctrl+R opens the tracker

nhwiki saves changes locally and remembers your last character.
  nhwiki tracker           Check the active character (initially Hero)
  nhwiki characters        List characters
  nhwiki character NAME    Switch to a character or create one
  nhwiki new NAME          Start a separate run with an unused name
  nhwiki bookmark TITLE    Save an article or a 'Title#Section'
  nhwiki bookmarks [N]     List bookmarks or open number N
  nhwiki unbookmark N      Remove bookmark N
  nhwiki note TEXT         Add a note
  nhwiki notes             List notes. Use notes edit N TEXT or notes delete N.
  nhwiki kit              Ascension checklist. Try nhwiki kit help.
  nhwiki intrinsics        Show the checklist
  nhwiki --live -i dashboard      Live overview (F2), monsters and remembered bags
  nhwiki --live -i nearby         Open articles for recent monsters and visible gear
  nhwiki --live -i tracker Meals, abilities, gear, prayers, dungeon, genocides,
                           conducts and nearby articles
  nhwiki intrinsic fire    Toggle fire resistance. Add on or off to set it.
  nhwiki protection N      Record the bonus. Use clear to unset it.
  nhwiki prayer TURN       Record your last prayer. Use clear to unset it.

Reset erases the active character's data. Run nhwiki -i and type reset
to review before confirming. In the shell, nhwiki reset requires --yes.

More examples
  nhwiki --brief cockatrice
  nhwiki bag of holding --section Explosion
  nhwiki --json search lizard stoning -n 5

Use nhwiki show TITLE for titles that match commands. Quote symbols
in the shell, e.g. nhwiki '?'. In the less pager, / finds and q exits."""


def plain_help():
	"""Print-friendly reference for a session without cursor controls."""
	return """\
At nhwiki> type a command and press Enter. Leave out shell quotes.

  price wand 200 12    Check a quote. Type price for more options.
  open BoH             Read Bag of holding. A title alone works too.
  /explosion           Find text in the current article or section
  find TEXT            Also find text here, ignoring case
  n / N                Next / previous match, wrapping at either end
  clear                Clear the search highlights
  search WORDS         Search the whole wiki for all words
  titles TEXT          Find partial titles and aliases
  links [TEXT]         List article links, optionally filtered by title
  sections             List headings in this article
  section NAME         Read a section, e.g. section Explosion
  1, 2, …              Open a numbered link, result or section
  next / prev          Page forward / backward. Enter also advances.
  back or b / forward  Return to a previous view or revisit it
  show                 Redraw the current screen
  help or ? / q        Show this help / quit

kit · check off gear by number. kit open N lists articles.
kit help · edit rows and save templates. kits · choose one.
live off disconnects. Only --live allows live on.
dashboard · see a summary. monsters · possible matches. bags · last contents.
Use #overview to refresh your branch and #conduct to check conduct in NetHack.
meals · inferred changes. abilities · next level grants. gear · risks.
prayers · reminder. dungeon add stash · current level note.
genocides plan lich · set a goal. conducts · read #conduct results.
nearby · choose a monster or item to open its article.

Each character keeps its own bookmarks, notes and tracker.
  tracker              See the current character and choose a list
  character NAME       Switch to a character or create one
  characters           List characters. Type a number to switch.
  new NAME             Keep this run and start another with a new name
  bookmark             Save the open article or section
  bookmark TITLE       Save a page by name, e.g. bookmark BoH
  bookmarks            List saved pages. Type a number to open one.
  unbookmark [N]       Remove bookmark N or the current page
  note TEXT            Add a note
  notes                Read your numbered notes
  notes edit N TEXT    Replace note N
  notes delete N       Delete note N
  intrinsics           Type a number to check or uncheck an intrinsic
  live                 Show detected race, role and level
  intrinsic fire on    Mark fire resistance. Use off to unmark it.
  protection N         Set the protection bonus
  prayer TURN          Record the last prayer turn
  reset [NEW NAME]     Erase only this run. Type yes to confirm or no to cancel.

Use protection clear or prayer clear to unset a number. Changes are
saved locally. You return to the last character when you reopen nhwiki.

Outside an article, /WORDS searches the wiki. Use open for a title
like Search or a number. Run nhwiki --help in your shell for options."""


_TOPICS = (
	("Find in article", """\
Open an article, then type / followed by text and press Enter.

  open BoH              Open Bag of holding
  /explosion            Find this text in the article
  n                     Jump to the next match
  N                     Jump to the previous match
  Esc                   Clear the highlights at an empty prompt

Press n or N without Enter. Matches wrap around at either end.
Use find bag of tricks to look for a phrase. Capitalization is ignored.
Punctuation is literal. In a section, you search just that section.

Type clear and press Enter to end a find. While a find is active,
use open newt for titles starting with n. To search the whole wiki,
type search explosion instead."""),
	("Move and follow links", """\
Type price for shop tools. With an empty prompt, use these keys.

  ↑ / ↓                 Select the previous / next link
  Shift-Tab / Tab       Move between links in the same order
  Enter or →            Open the selected link, result or section
  ← or Backspace        Go back to your place or close a list
  Space or Page Down    Scroll down a screen
  Page Up               Scroll up a screen
  Home / End            Jump to the top / bottom

The destination above the prompt can differ from the linked words.
Try open BoH, then press ↓ twice to select “magical”. Enter opens
Magical item. Press ← to return. Type forward to revisit that page.

While typing, ← and → move the cursor. Esc clears your input."""),
	("Search the wiki", """\
At nhwiki> type a command and press Enter. No quotes are needed.

  search lizard stoning    Find articles containing both words
  titles wand of w         Find part of a title or alias
  open BoH                 Open an article by name or abbreviation
  links wand               List article links containing “wand”
  sections                 List the article's headings
  section Explosion        Read this heading and its subsections

Choose a result with ↑/↓ and Enter, or type its number and Enter.
Type back or press ← to return. Use forward to revisit a result.

Outside an article, /WORDS also searches the wiki. Inside an article,
/TEXT searches that article. Use open ? or open 1 for symbol pages."""),
	("Shell commands", """\
Run these in your shell. Type q and Enter to leave the reader first.

  nhwiki -i Lizard            Browse from a starting article
  nhwiki -i --plain           Use a line prompt with numbered links
  nhwiki --brief cockatrice   Show stats and a short introduction
  nhwiki --sections BoH       List the headings in Bag of holding
  nhwiki BoH -s Explosion     Read a section
  nhwiki --links BoH          List internal links
  nhwiki --raw BoH            Show original wiki markup
  nhwiki show search          Read the article named Search
  nhwiki '?'                  Quote symbols in the shell
  nhwiki --help               List command-line options

If a long article opens in the less pager, press / to find text
or q to leave. Add --no-pager to print directly."""),
	("Offline data", """\
Run these in your shell to manage the wiki on this machine.

  nhwiki info                 Show the date, size and database path
  nhwiki update               Download and index the latest copy
  nhwiki update wiki.xml.gz   Import a local file without internet
  nhwiki --db wiki.db info    Inspect a different database

Only update without a file needs internet. You can also import
uncompressed XML. Use the current-pages export from NetHackWiki.

For scripts, add --json to get structured output. For example,
nhwiki --json search lizard stoning -n 5 returns up to five results.
Use nhwiki -i -n 30 for up to 30 results per interactive search."""),
	("Characters and reset", """\
Every character has separate bookmarks, notes and intrinsics.
You start as Hero. nhwiki saves changes locally as you make them.

  Ctrl+R or tracker    Check the active character and open a list
  new Ada              Keep this run and start one named Ada
  characters           Choose a character with ↑/↓ and Enter
  character Ada        Return to Ada, or create Ada if missing

The last character opens next time. Use new with an unused name
to keep the previous run. Press Esc to end a find before typing new.

To erase this run, type reset and press Enter. Check the character
name, then type yes and press Enter to confirm. Esc or no cancels.
Use reset Bea to give the cleared run a new name. Other characters
and the offline wiki stay intact."""),
	("Bookmarks", """\
Open an article or section and press Ctrl+B to save it.
Press Ctrl+L to list this character's bookmarks, even after a restart.
Use ↑/↓ and Enter to open one. Press ← to go back.

You can also type these commands and press Enter.

  bookmark                Save the article or section you are reading
  bookmark BoH            Save Bag of holding by name
  bookmark BoH#Explosion  Save just this section
  bookmarks               List the saved pages
  bookmarks 2             Open the second bookmark
  unbookmark              Remove the open page from bookmarks
  unbookmark 2            Remove the second bookmark

In your shell, try nhwiki bookmarks or nhwiki bookmarks 1."""),
	("Notes and intrinsics", """\
kit · Enter checks a row, → opens item choices. kit help edits.
Ctrl+R · tracker. F2 · tracker or dashboard with --live.
bags · last contents. Use #overview and #conduct in NetHack.
  note Stash on Dlvl 4       Add a note for this character
  notes                      List numbered notes
  notes edit 1 Stash moved   Replace note 1
  notes delete 1             Delete note 1
intrinsics · ↑/↓ then Enter or type a number to toggle a check.
+ means expected from race, role or gear. x means checked by you.
XL = experience level. Try Ctrl+X in NetHack if identity is missing.
  intrinsic fire             Toggle fire resistance
  intrinsic fire on          Mark it. Use off to unmark it.
  protection 3               Set your protection bonus
  prayer 840                 Record the turn of your last prayer
Use prayer clear or protection clear to unset either number."""),
)

_INDEX = "\n".join(f"  {number}  {title}" for number, (title, _) in enumerate(_TOPICS, 2))
GUIDE = (
	("Start here", f"""\
Type BoH and press Enter. Use ↑/↓ to pick a link, Enter to open it
and ← to go back. Try /explosion, Enter, then n or N for more hits.
Use search WORDS for the whole wiki. Type q and Enter to quit.
Press a number for a topic or ←/→ to change topics.

  1  Start here
{_INDEX}
↑/↓ scroll. Esc closes help. F1 opens help even while typing."""),
	*_TOPICS,
)
