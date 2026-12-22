import re
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()

# ground truth from the PDF's Type0 ToUnicode
s = doc.xref_stream(5).decode("latin-1")
truth = {}
for a, b in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", s):
    cid, uni = int(a, 16), int(b, 16)
    if uni != 0xFFFD:
        truth[cid] = chr(uni)
print("ground-truth entries:", len(truth))

cmap = ft.getBestCmap()
name2uni = {}
for cp, nm in cmap.items():
    name2uni.setdefault(nm, []).append(chr(cp))

print(f"{'gid':>6} {'glyphname':<18} {'cmap':<8} {'truth':<6}")
for gid in sorted(truth):
    nm = order[gid] if gid < len(order) else "?"
    cm = "".join(name2uni.get(nm, [])) or "-"
    print(f"{gid:6d} {nm:<18} {cm:<8} {truth[gid]!r}")

print("\n--- glyph names around 264..292 ---")
for gid in range(260, 293):
    print(gid, order[gid], "cmap=", "".join(name2uni.get(order[gid], [])) or "-")

# how many of the font's glyph names are meaningful (non .notdef/glyphN)?
import collections
kinds = collections.Counter()
for nm in order:
    if nm.startswith(".notdef"):
        kinds[".notdef"] += 1
    elif re.fullmatch(r"glyph\d+", nm):
        kinds["glyphN"] += 1
    else:
        kinds["named"] += 1
print("\nglyph name kinds:", kinds)
named = [nm for nm in order if not nm.startswith(".notdef") and not re.fullmatch(r"glyph\d+", nm)]
print("sample named glyphs:", named[:30])
doc.close()
