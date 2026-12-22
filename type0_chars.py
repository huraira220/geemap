import re
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\type0_bfchar.txt"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()

s = doc.xref_stream(5).decode("latin-1")
pairs = {}
for a, b in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", s):
    pairs[int(a, 16)] = int(b, 16)

lines = [f"bfchar pairs={len(pairs)}"]
for cid in sorted(pairs):
    uni = pairs[cid]
    ch = chr(uni) if uni < 0x110000 else "?"
    if 0x20 <= uni <= 0xFFFF and ch.strip():
        lines.append(f"cid={cid:5d} gid={cid:5d} char={ch!r} U+{uni:04X} glyph={order[cid] if cid < len(order) else '?'}")
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("wrote", OUT, len(lines))
doc.close()
