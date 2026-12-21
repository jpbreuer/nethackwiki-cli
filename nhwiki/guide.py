"""Offline help for the full screen, line prompt and shell."""

CLI_HELP = """\
  nhwiki update [FILE]     Download the wiki or import XML or XML.gz
  nhwiki info              Check the local copy and its location
  nhwiki -i [TITLE]        Start browsing with optional article TITLE
  nhwiki TITLE ...         Read an article and follow redirects
  nhwiki search WORDS ...  Find articles containing all the words
  nhwiki titles TEXT ...   Find partial titles and aliases

Try nhwiki -i BoH to open Bag of holding. Press F1 or ? for help.
  ↑/↓ select a link       Enter opens it and ← goes back
  /explosion then Enter   Find here, then n for next or N for previous
  search lizard stoning   Search the whole wiki from any article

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
With the prompt empty, use these keys to read and explore.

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
)

_INDEX = "\n".join(f"  {number}  {title}" for number, (title, _) in enumerate(_TOPICS, 2))
GUIDE = (
	("Start here", f"""\
Type a title such as bag of holding and press Enter.
Use ↑/↓ to select a link, Enter to open it and ← to go back.
Try /explosion and Enter, then n or N to jump between matches.
Use search WORDS for the whole wiki. Type q and Enter to quit.

Press a number to choose a topic or ←/→ to change topics.
  1  Start here
{_INDEX}

Use ↑/↓ or Page Up/Down to scroll. Esc, ? or F1 closes help.
Press F1 even while typing, or ? at an empty prompt, to reopen it."""),
	*_TOPICS,
)
