import re
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\type0_truth.txt"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()

s = doc.xref_stream(5).decode("latin-1")

bfchar = {}
for a, b in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", s):
    bfchar[int(a, 16)] = int(b, 16)
bfrange = {}
for a, b, c in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", s):
    lo, hi, base = int(a, 16), int(b, 16), int(c, 16)
    for k in range(lo, hi + 1):
        bfrange[k] = base + (k - lo)

lines = [f"bfchar={len(bfchar)} bfrange={len(bfrange)}"]
merged = dict(bfrange)
merged.update(bfchar)

for cid in sorted(merged):
    uni = merged[cid]
    ch = chr(uni) if uni < 0x110000 else "?"
    lines.append(f"cid={cid:6d} hex={uni:04X} char={ch!r} glyph={order[cid] if cid < len(order) else '?'}")
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("wrote", OUT, "entries", len(merged))
doc.close()
