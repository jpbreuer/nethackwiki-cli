"""Present the live NetHack curses windows in a terminal pane."""
import os
import re
from functools import lru_cache

from pyte.screens import Char
try:
	if os.getenv("TERM_PROGRAM") != "iTerm.app" or os.getenv("TMUX") or os.getenv("STY") or not os.path.isfile("/System/Library/Fonts/Menlo.ttc"):
		raise ImportError
	from . import maptext
except (ImportError, OSError):
	maptext=None

# NetHack's bordered curses grid. Keep a generous scrollback for wrapped lines.
COLS, ROWS = 204, 75
MSG = ROWS - 29
MAP = MSG + 3
BLANK = Char(" ")
PLAIN = dict(zip("┌┐└┘├┤┬┴┼─│", "+++++++++-|"))
INK = "#d5dfe9"
BG = "#070c12"
EDGE = "#516575"
ACCENT = "#7be3ce"
PALETTE = {
	"default": INK, "black": "#71808a", "red": "#ea6565", "green": "#5fca79",
	"brown": "#c58c5d", "blue": "#689be8", "magenta": "#c68bd4", "cyan": "#53cacc",
	"white": "#b9c5ce", "brightblack": "#81919d", "brightred": "#ff8c40",
	"brightgreen": "#9aef7d", "brightbrown": "#f8da67", "brightyellow": "#f8da67",
	"brightblue": "#8abaff", "brightmagenta": "#ffa8e5", "brightcyan": "#68eaf4",
	"brightwhite": "#ffffff", "yellow": "#fbda65",
}


def color(key):
	return PALETTE.get(key, "#" + key if len(key) == 6 and all(c in "0123456789abcdef" for c in key) else INK)


def colors(cell):
	fg = "#ffffff" if cell.bold and cell.fg == "default" else color(cell.fg)
	bg = BG if cell.bg == "default" else color(cell.bg)
	if cell.reverse:
		fg, bg = bg, fg
	return fg, bg


@lru_cache(500)
def ansi(fg, bg=BG, underline=False):
	def rgb(c):
		return ";".join(str(int(c[i:i+2],16)) for i in (1,3,5))
	return "\033[0;" + ("4;" if underline else "") + "38;2;" + rgb(fg) + ";48;2;" + rgb(bg) + "m"


def locate(x,y):
	return f"\033[{y+1};{x+1}H"


def styled(row, cursor=-1):
	out = []
	last = None
	for i,c in enumerate(row):
		style = ansi(BG,"#ffdc77") if i == cursor else ansi(*colors(c),c.underscore)
		if style != last:
			out.append(style)
			last = style
		out.append(PLAIN.get(c.data,c.data))
	return "".join(out)


def string(row):
	return "".join(c.data for c in row)


def tombstone_bounds(rows):
	"""Find the death report even when curses mixes ASCII and line drawing."""
	for y in range(2, len(rows) - 2):
		if "REST" not in rows[y] or "IN" not in rows[y+1] or "PEACE" not in rows[y+2]:
			continue
		center = rows[y].find("REST") + 2
		# Use the repeated vertical sides. The horizontal rules may be
		# broken where the report crosses the map and inventory dividers.
		edges = [x for x in range(COLS)
			if all(rows[j][x] in "│|" for j in (y, y+1, y+2))]
		left = max((x for x in edges if x < center), default=-1)
		right = min((x for x in edges if x > center), default=COLS)
		if left < 0 or right >= COLS or right-left < 20:
			continue
		top, bottom = y, y+2
		while top > 0 and rows[top][left] in "│|" and rows[top][right] in "│|":
			top -= 1
		while bottom < ROWS-1 and rows[bottom][left] in "│|" and rows[bottom][right] in "│|":
			bottom += 1
		if bottom - top >= 12:
			return left, top, right+1, bottom+1
	return None


def menu_bounds(rows):
	"""Find an actual curses overlay, ignoring the four permanent windows."""
	tomb = tombstone_bounds(rows)
	if tomb:
		return tomb
	for y, row in enumerate(rows):
		for top in re.finditer("┌[─-]+┐", row):
			x, end = top.span()
			if (x, end) == (0, 82) and y in (0, MSG + 2, ROWS - 4):
				continue
			if (x, end) == (82, COLS) and y == 0:
				continue
			bottom = "└" + "─" * (end - x - 2) + "┘"
			for j in range(y + 2, len(rows)):
				if rows[j][x:end].replace("-", "─") == bottom:
					return x, y, end, j + 1
	return None


def game_grid(rows):
	"""Recognize the fixed curses geometry even during partial border redraws."""
	# The caller checks for a complete menu first. A stray corner, a missing
	# border segment or ASCII line drawing alone must not hide the dungeon.
	def divider(y):
		return sum(c in "─-" for c in rows[y][1:81]) >= 76

	edges = (0, MSG + 1, MSG + 2, ROWS - 5, ROWS - 4, ROWS - 1)
	separators = sum(divider(y) for y in edges)
	rail = sum(row[81] in "│|" for row in rows[MAP:MAP + 21])
	status = "St:" in rows[-3][:81] and "HP:" in rows[-2][:81]
	return (separators >= 5 and rail >= 18) or (status and (separators >= 3 or rail >= 18))


def messages(lines, cursor, slots):
	# NetHack wraps at 77 columns, splitting on spaces. Count only certain
	# breaks. Extra fragments, grouped messages and live prompts stay visible.
	rows = [row[1:81] for row in lines[1:MSG+1]]
	used = [i for i,row in enumerate(rows) if string(row).strip()]
	if cursor and 1<=cursor[1]<=MSG:
		used.append(cursor[1]-1)
	end = max(used,default=0)+1
	start = end-1
	breaks = 0
	while start>0:
		prior = string(rows[start-1]).rstrip()
		following = string(rows[start]).lstrip().split(" ",1)[0]
		if prior and len(prior.encode())+len(following.encode())+1 <= 77:
			breaks += 1
		if breaks>=6 and end-start>=slots and not any(c.bold and c.data.strip() for c in rows[start-1]):
			break
		start -= 1
	while start<end-1 and not string(rows[start]).strip():
		start += 1
	return rows[start:end], start+1


def title(label, width):
	text = " " + label + " "
	if len(text)>width:
		text = text[:width]
	return ansi(ACCENT)+text+ansi(EDGE)+"-"*(width-len(text))


def wrapped(row,width):
	while len(row)>width:
		index=string(row[:width+1]).rfind(" ")
		if index<=0:
			index=width
		yield row[:index]
		row=row[index:]
		while row and row[0].data==" ":
			row=row[1:]
	yield row


def log_rows(lines,cursor,width,slots):
	history,origin=messages(lines,cursor,slots)
	output=[]
	for n,row in enumerate(history):
		end=len(string(row).rstrip())
		if cursor and cursor[1]==origin+n and 1<=cursor[0]<=80:
			row=list(row)
			x=cursor[0]-1
			end=max(end,x+1)
			row[x]=row[x]._replace(fg="070c12",bg="ffdc77",reverse=False)
		if end:
			output.extend(wrapped(row[:end],width))
	return output


def centre(size,available,point):
	return min(max(size-available,0),max(0,point-available//2))


# Read the game's own inventory descriptions before shortening them. The
# letters remain NetHack's, including when the user reassigns one.
GEAR_MARKER = re.compile(
	r" \((?:(?P<worn>being worn|being donned|being doffed|embedded in your skin)"
	r"|(?P<hand>on (?:left|right) [^)]*)"
	r"|(?P<weapon>weapon in [^)]*|wielded(?: in [^)]*)?|tethered to [^)]*)"
	r"|(?P<ready>in quiver(?: pouch)?|at the ready))(?:[;,] [^)]*)?\)"
)


def equipment_slot(marker):
	if marker.lastgroup=="hand":
		return "Left" if marker["hand"].startswith("on left") else "Right"
	return {"weapon":"Weapon","worn":"Worn","ready":"Ready"}[marker.lastgroup]


def inventory(lines):
	items=[]
	equipped=[]
	group=""
	for row in lines[1:-1]:
		cells=row[83:-1]
		raw=string(cells).rstrip()
		if not raw:
			continue
		if len(raw)<5 or raw[0]!=" " or raw[2:4]!=") ":
			if cells[0].reverse:
				group=raw.partition(" [")[0].strip()
			continue
		name=raw[4:]
		marker=GEAR_MARKER.search(name)
		if marker:
			equipped.append((equipment_slot(marker),raw[1],name[:marker.start()],cells[4]))
		name=re.split(r" \((?:alternate weapon|weapon in |being worn|on (?:right|left) |wielded|in quiver|at the ready|tethered to |embedded in )",name,1)[0]
		items.append((group,raw[1],name,cells[4]))
	return items,equipped


# Use NetHack's own object symbols to make room for the distinct part
# of each item's name. A grouped list already gives the class in its heading.
SYMBOLS={"scroll":"?", "spellbook":"+", "potion":"!", "ring":"=", "wand":"/", "amulet":'"'}
CLASS_NAME=re.compile(r"\b(scroll|spellbook|potion|ring|wand|amulet)s? of ")


def fit_item(name,width,grouped=False,equipment=False):
	if len(name)>width or not equipment and width<=21:
		name=re.sub(r"\b(uncursed|blessed|cursed)\b",lambda m:m[0][0].upper(),name)
	if len(name)>width or not equipment and width<=21:
		name=CLASS_NAME.sub(lambda m:"" if grouped else SYMBOLS[m[1]]+" ",name,1)
	for src,dst in (("cloak of magic resistance","cloak of MR"),("resistance","res."),
			(" (0:", " ("),("quarterstaff","q.staff"),("detection","detect."),("enlightenment","enlight.")):
		if len(name)>width:
			name=name.replace(src,dst)
	if len(name)>width:
		name=name[:max(0,width-3)].rstrip()+"..."
	return name


def item_label(item,width,grouped=False,equipment=False):
	group,key,name,cell=item
	before=group.ljust(6)+" " if equipment and width>=33 else ""
	prefix=before+key+") "
	name=fit_item(name,width-len(prefix),grouped,equipment)
	return ansi(ACCENT if equipment else "#90afc1")+prefix+ansi(*colors(cell),cell.underscore)+name


def side_rows(items,width,room,offset):
	# Omit group headings before sacrificing any visible items.
	pad=[]
	last=""
	for item in items:
		if item[0]!=last:
			last=item[0]
			pad.append(ansi(ACCENT)+last[:width])
		pad.append(item_label(item,width,grouped=True))
	if len(pad)<=room:
		return pad,0
	pad=[item_label(item,width) for item in items]
	if len(pad)<=room:
		return pad,0
	visible=max(1,room-1)
	overflow=len(pad)-visible
	start=min(offset,overflow)
	hint=f"{start+1}-{start+visible}/{len(pad)} PgDn"
	return pad[start:start+visible]+[ansi(ACCENT)+hint[:width]],overflow


def map_geometry(w,h,overview=False):
	ss=1
	space=(4 if h>=30 or w>=104 else 3) if h<34 else 3+ss*2
	if space==4 and w*h>2*160*(h-space-5):
		space=3
	available=h-space-5
	# Keep the map large without losing sight of the pack. Increase text
	# size only when ordinary cells would occupy less than half the pane.
	double=h>=42 or w>=160 or (w*h>2*80*min(21,available))
	sx=2 if double and not overview else 1
	sy=2 if sx==2 and (h>=42 or (w*h>2*(w-40)*21 and available>=24)) else 1
	if sy==2:
		sy=max(2,(h-10)//21)
	side=0
	if w>=104:
		# Keep 80 columns for the unscaled overview. Prefer a wider
		# item list when the remaining area can still fit the dungeon.
		goal=min(52,max(32,round(w*.28)))
		grid_height=min(21,available//sy)*sy
		min_width=(w*h+2*grid_height-1)//(2*grid_height)
		if overview:
			side=min(goal,w-80)
		else:
			side=min(goal,w-((min_width+sx-1)//sx)*sx)
		side=min(w-80,max(0,side//sx*sx))
		if side<19:
			side=0
	main=(w-side)//sx*sx
	grid=main if sx==2 else min(main,80)
	needed=(w*h+2*grid*sy-1)//(2*grid*sy)
	maximum=max(5,h-space-min(21,needed)*sy)
	maximum=min(maximum,max(5,h-space-21))
	nominal=min(maximum,max(5,min(10,h-space-21*sy)))
	return sx,sy,nominal,space,ss,main,maximum


class Frame:
	def __init__(self,w,h,pixels=None):
		self.strips={}
		self.pixels=pixels
		self.w=w
		self.h=h
		self.rows=[""]*h
		self.overflow=0

	def set(self,y,text):
		self.rows[y]=text

	def game(self,lines,cursor,overview=False,offset=0):
		w,h=self.w,self.h
		sx,sy,nominal,space,ss,main,maxrows=map_geometry(w,h,overview)
		side=w-main if w-main>=15 else 0
		items,equipped=inventory(lines)
		top_width=main if side else w
		rows=log_rows(lines,cursor,top_width-1,nominal)
		top=min(maxrows,max(nominal,len(rows),len(equipped) if side else 0))
		if len(rows)>top:
			# Coalesce adjacent fragments without cutting off long messages.
			packed=[]
			merges=len(rows)-top
			for row in rows:
				if merges and packed and len(packed[-1])+len(row)+2<top_width:
					merges-=1
					packed[-1]=packed[-1]+[BLANK,BLANK]+row
				else:
					packed.append(row)
			rows=packed
		head=1 if space>=4 else 0
		if head:
			label=title("Messages",top_width)
			if side:
				label+=title("Equipped",side)
			self.set(0,label)
		for i,row in enumerate(rows[-top:]):
			self.set(head+i,ansi(INK)+" "+styled(row))
		if side:
			for j in range(top):
				y=head+j
				line=self.rows[y]+locate(main,y)+ansi(EDGE)+"| "
				if not head and not j:
					line+=ansi(ACCENT)+"Equipped  "
				if j==top-1 and len(equipped)>top:
					line+=ansi(ACCENT)+f"+{len(equipped)-top+1} more (i)"
				elif j<len(equipped):
					line+=item_label(equipped[j],side-2-(10 if not head and not j else 0),equipment=True)
				elif not j:
					line+=ansi(EDGE)+"None"
				self.set(y,line)

		viewrows=h-space-top
		raster=self.pixels and not overview
		nx,ny=min(80,main),min(21,viewrows)
		if raster:
			nx,ny=80,21
		grid=[]
		player=inside(cursor,1,MAP,80,21)
		hero=next(((x,y) for y,row in enumerate(lines[MAP:MAP+21])
			for x,c in enumerate(row[1:81]) if c.data=="@"),(40,10))
		ax,ay=player or hero
		x0=centre(80,nx,ax)
		y0=centre(21,ny,ay)
		xoffset=(main-nx)//2
		first=head+top+1
		yoffset=first+(viewrows-ny)//2
		label="Dungeon"
		if overview:
			label+="    Ctrl+]  auto size"
		elif (nx<80 or ny<21) and max(sx,sy)==2:
			label+="    Ctrl+]  overview"
		elif raster:
			label+="    Ctrl+]  normal size"
		header=title(label,top_width)
		if side:
			header+=title("Inventory   i for details" if side>=28 else "Inventory  (i)",side)
		self.set(head+top,header)
		for j in range(ny):
			row=lines[MAP+y0+j][1+x0:1+x0+nx]
			highlight=ax-x0 if player and ay==y0+j else -1
			y=yoffset+j
			if raster:
				pw,ph=self.pixels
				cells=tuple((cell.data,*(colors(cell) if i!=highlight else (BG,"#ffdc77")),
					cell.bold,cell.underscore) for i,cell in enumerate(row))
				grid.append(cells)
			else:
				self.set(y,ansi(INK)+" "*xoffset+styled(row,highlight))
		if grid:
			image=maptext.level(grid,pw*main,ph*viewrows,BG)
			self.strips[first]=(viewrows,locate(0,first)+image)
		if side:
			entries,self.overflow=side_rows(items,side-2,viewrows,offset)
			for j in range(viewrows):
				y=first+j
				text=self.rows[y]+locate(main,y)+ansi(EDGE)+"| "
				if j<len(entries):
					text+=entries[j]
				self.set(y,text)
		sy0=h-ss*2
		if space==3+ss*2:
			self.set(sy0-1,title("",w))
		for i,r in enumerate(lines[ROWS-3:ROWS-1]):
			s=r[1:81]
			if w<80:
				text=" ".join(string(s).split())[:w]
				self.set(sy0+i,ansi(INK)+text)
			else:
				self.set(sy0+i,ansi(INK)+" "*((w-80)//2)+styled(s))


def inside(cursor,x,y,w,h):
	if cursor and x<=cursor[0]<x+w and y<=cursor[1]<y+h:
		return cursor[0]-x,cursor[1]-y

def dialog(frame,lines,cursor,offset,strings,bounds):
	# Centre the whole menu. Page keys expose overflow in shorter panes.
	if bounds:
		x0,y0,x1,y1=bounds
	else:
		x0=y0=0
		y1=ROWS
		while y1>1 and not strings[y1-1].strip():
			y1-=1
		x1=max(1,max(len(s.rstrip()) for s in strings[:y1]))
	rows=[]
	for y in range(y0,y1):
		row=lines[y][x0:x1]
		if cursor and cursor[1]==y and x0<=cursor[0]<x1:
			x=cursor[0]-x0
			row[x]=row[x]._replace(bg="ffdc77",fg="070c12",reverse=False)
		rows.append(row[:frame.w])
		if string(row[frame.w:]).strip(" │─┘┐"):
			rows.extend(wrapped(row[frame.w:],frame.w))
	n=frame.h if len(rows)<=frame.h else frame.h-1
	frame.overflow=max(0,len(rows)-n)
	at=min(frame.overflow,offset)
	pad=" "*max(0,(frame.w-x1+x0)//2)
	for j,row in enumerate(rows[at:at+n]):
		frame.set(max(0,(frame.h-len(rows))//2)+j,ansi(INK)+pad+styled(row))
	if frame.overflow:
		frame.set(n,title(f"PgUp / PgDn   {at+1}-{at+n} of {len(rows)}",frame.w))


def output(text):
	data=memoryview(text.encode("utf-8"))
	while data:
		data=data[os.write(1,data):]


class Pane:
	def __init__(self,screen,publisher):
		self.screen=screen
		self.prev=[]
		self.strips={}
		self.size=None
		self.overview=False
		self.offset=self.overflow=0
		self.in_game=False
		self.publisher=publisher
		import pyte
		self.feed=pyte.ByteStream(screen).feed

	def resize(self):
		self.size=None

	def refresh(self):
		self.draw(*os.get_terminal_size(0))

	def keys(self,data):
		if self.size and (self.size[0]<40 or self.size[1]<18):
			return b""
		if data==b"\x1d" and self.in_game:
			self.offset=0
			self.overview=not self.overview
		elif self.overflow and self.size and data in (b"\033[5~",b"\033[6~"):
			self.offset=max(0,min(self.overflow,self.offset+(min(7,self.size[1]-3) if self.in_game else self.size[1]-3)*(1 if data==b"\033[6~" else -1)))
		else:
			self.offset=0
			if data==b"\x12":
				self.size=None
			return data
		if self.size:
			self.draw(*self.size)
		return b""

	def draw(self,w,h):
		s=self.screen
		reset=self.size!=(w,h)
		self.size=w,h
		c=None if s.cursor.hidden else (s.cursor.x,s.cursor.y)
		lines=[[s.buffer[j][i] for i in range(COLS)] for j in range(ROWS)]
		if self.publisher and not self.publisher.identity:
			from .innate import identify
			self.publisher.identity=identify(string(row) for row in lines)
		frame=Frame(w,h,maptext.cell_size() if maptext else None)
		strings = [string(row) for row in lines]
		bounds = menu_bounds(strings)
		playing = bounds is None and game_grid(strings)
		if playing != self.in_game or bounds != getattr(self, "bounds", None):
			self.bounds = bounds
			self.offset = 0
			reset = True
		self.in_game = playing
		if w<40 or h<18:
			frame.set(0,ansi(INK)+"Enlarge the NetHack pane"[:w])
		elif self.in_game:
			frame.game(lines,c,self.overview,self.offset)
			if self.publisher:
				try:
					items,gear=inventory(lines)
					stats=[string(row[1:81]).strip() for row in lines[ROWS-3:ROWS-1]]
					self.publisher.monitor.scan([string(row) for row in lines[:MSG+2]],stats,s,(MAP,1))
					self.publisher.update(stats,[v[2] for v in items],[v[2] for v in gear])
				except (ValueError,OSError):
					self.publisher=None
		else:
			dialog(frame,lines,c,self.offset,strings,bounds)
			if self.publisher and self.publisher.last:
				try:
					prev=self.publisher.last
					self.publisher.monitor.scan([string(row) for row in lines],[])
					self.publisher.update(prev["stats"],prev["items"],prev["equipped"])
				except (ValueError,OSError):
					self.publisher=None
		self.overflow=frame.overflow
		out=[]
		redraw=set()
		for y,(height,old) in self.strips.items():
			if y not in frame.strips or frame.strips[y][0]!=height:
				redraw.update(range(y,y+height))
		if not self.prev:
			out.append("\033[?1049h\033[?1h\033=\033[?7l\033[?25l")
		out.append("\033[?2026h")
		if reset:
			out.append("\033[0m\033[2J")
		for j,line in enumerate(frame.rows):
			if reset or j in redraw or self.prev[j]!=line:
				redraw.add(j)
				out.append(locate(0,j)+ansi(INK)+"\033[2K"+line)
		for y,(height,strip) in frame.strips.items():
			if reset or self.strips.get(y)!=(height,strip) or any(row in redraw for row in range(y,y+height)):
				out.append(strip)
		self.strips=frame.strips
		output("".join(out)+"\033[0m\033[H\033[?2026l")
		self.prev=frame.rows

	def close(self):
		if self.publisher:
			try:
				self.publisher.close()
			except (OSError,ValueError,AttributeError):
				pass
		if self.prev:
			output("\033[?2026l\033[0m\033[?7h\033[?1l\033>\033[?25h\033[?1049l")
			self.prev=[]
			self.size=None


def environment():
	options = os.getenv("NETHACKOPTIONS", "")
	if options.startswith(("/", "@", "~")):
		raise ValueError("Custom layout needs inline NETHACKOPTIONS. Use --native with a config path.")
	settings = ("windowtype:curses,symset:plain,statuslines:2,align_message:top,"
		"align_status:bottom,perm_invent,time,color")
	env = dict(os.environ, TERM="xterm-256color", NCURSES_NO_UTF8_ACS="1",
		NETHACKOPTIONS=",".join(filter(None, (options, settings))))
	for key in ("COLUMNS", "LINES"):
		env.pop(key, None)
	return env
