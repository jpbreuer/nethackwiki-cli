"""Render the dungeon only, using iTerm2's sixel support.

A sixel encodes a column of six pixels in one printable byte. Using these
for the map leaves message, equipment and pack rows as ordinary text.
No files, network or terminal font setting changes are involved.
"""
import fcntl
import struct
import termios
from functools import lru_cache
from PIL import ImageFont


def cell_size():
	rows,cols,pw,ph=struct.unpack("HHHH",fcntl.ioctl(1,termios.TIOCGWINSZ,b"\0"*8))
	if cols and rows and 4<=pw/cols<=64 and 8<=ph/rows<=128:
		return pw//cols,ph//rows


@lru_cache(24)
def face(size,bold):
	return ImageFont.truetype("/System/Library/Fonts/Menlo.ttc",size,index=int(bold),
		layout_engine=ImageFont.Layout.BASIC)


def repeat(symbol,count):
	if count<=3:
		return symbol*count
	return f"!{count}{symbol}"


@lru_cache(2048)
def masks(char,bold,underline,width,height):
	font=face(max(6,min(round(width*1.61),round(height*.86))),bold)
	mask,(dx,dy)=font.getmask2(char,mode="L",anchor="mm")
	mw,mh=mask.size
	pixels=bytes(mask)
	left,top=width//2+dx,height//2+dy
	pieces=[]
	for y in range(0,height,6):
		levels=[bytearray(width) for _ in range(3)]
		for bit in range(min(6,height-y)):
			line=y+bit-top
			if 0<=line<mh:
				for x in range(max(0,left),min(width,left+mw)):
					v=pixels[line*mw+x-left]
					if v>30:
						levels[0 if v<103 else 1 if v<190 else 2][x] |= 1<<bit
			if underline and y+bit==height-2:
				for x in range(width):
					levels[2][x]|=1<<bit
		parts=[]
		for level in levels:
			parts.append("".join(chr(63+n) for n in level) if any(level) else "")
		pieces.append(tuple(parts))
	return tuple(pieces)


@lru_cache(512)
def rgb(s):
	return tuple(int(s[i:i+2],16) for i in (1,3,5))


@lru_cache(1024)
def blend(fg,bg,level):
	return tuple(round((a*level + b*(3-level))*100/765)
		for a,b in zip(rgb(fg),rgb(bg)))


@lru_cache(100)
def strip(cells,width,ch,base,palette=None):
	# Generate scanlines only for occupied glyphs. Unchanged rows are
	# cached and don't have to be drawn again when the hero takes a step.
	cw=width//len(cells)
	ink={blend(base,base,3):0} if palette is None else dict(palette)
	bands=[{} for _ in range((ch+5)//6)]
	backgrounds=[{} for _ in bands]
	def add(band,color,x,pattern):
		k=ink.setdefault(color,len(ink))
		if k not in band:
			band[k]=[0,[]]
		end,pieces=band[k]
		if x>end:
			pieces.append(repeat("?",x-end))
		pieces.append(pattern)
		band[k][0]=x+cw
	for j,(char,fg,bg,bold,underline) in enumerate(cells):
		if bg==base and char==" " and not underline:
			continue
		offset=j*width//len(cells)
		if bg!=base:
			for n,band in enumerate(backgrounds):
				solid=chr(62+(1<<min(6,ch-6*n)))
				add(band,blend(bg,bg,3),offset,repeat(solid,cw))
		if char!=" " or underline:
			for band,levels in zip(bands,masks(char,bold,underline,cw,ch)):
				for level,pattern in enumerate(levels,1):
					if pattern and fg!=bg:
						add(band,blend(fg,bg,level),offset,pattern)
	parts=[f'\033P0;1;0q"1;1;{width};{ch}']
	for (r,g,b),k in (ink.items() if palette is None else ()):
		parts.append(f"#{k};2;{r};{g};{b}")
	for n,band in enumerate(bands):
		if n:
			parts.append("-")
		parts.append("#0"+repeat(chr(62+(1<<min(6,ch-6*n))),width))
		for k,(_,chunks) in (*backgrounds[n].items(),*band.items()):
			parts.extend((f"$#{k}","".join(chunks)))
	parts.append("\033\\")
	return "".join(parts if palette is None else parts[1:-1])


def level(rows,width,height,base):
	# Sixel scanlines span six pixels. Share a palette across the level
	# and divide the available scanlines evenly among all 21 map rows.
	colors={blend(base,base,3):0}
	for row in rows:
		for _,fg,bg,_,_ in row:
			for n in range(4):
				colors.setdefault(blend(fg,bg,n),len(colors))
	palette=tuple(colors.items())
	bands=height//6
	parts=[f'\033P0;1;0q"1;1;{width};{bands*6}']
	for (r,g,b),k in palette:
		parts.append(f"#{k};2;{r};{g};{b}")
	for j,row in enumerate(rows):
		if j:
			parts.append("-")
		ch=6*(round((j+1)*bands/len(rows))-round(j*bands/len(rows)))
		parts.append(strip(row,width,ch,base,palette))
	parts.append("\033\\")
	return "".join(parts)
