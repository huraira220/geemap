import pymupdf, io
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONT = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"

doc = pymupdf.open(PDF)

print("=== get_texttrace sample (page 10) ===")
tr = doc[9].get_texttrace()
print("spans:", len(tr))
for sp in tr[:3]:
    print("  keys:", sorted(sp.keys()))
    print("  font:", sp.get("font"), "wmode:", sp.get("wmode"), "type:", sp.get("type"))
    ch = sp.get("chars", [])
    print("  nchars:", len(ch))
    for c in ch[:8]:
        print("     ", c)

print("\n=== installed font ===")
ft = TTFont(FONT, fontNumber=0)
order = ft.getGlyphOrder()
print("numGlyphs:", len(order), "tables:", sorted(ft.keys()))
num = ft["maxp"].numGlyphs
print("maxp numGlyphs:", num)

# check glyph ids referenced in the PDF encoding exist
enc = doc.xref_object(1235)
print("\nTT18o00 first encoding entries present in font?")
import re
nums = [int(m) for m in re.findall(r"\.notdef(\d+)", enc)][:12]
for n in nums:
    nm = order[n] if n < len(order) else "OUT-OF-RANGE"
    print(f"  gid {n} -> {nm}")

# reverse cmap
cmap = ft.getBestCmap()
print("\ncmap entries:", len(cmap))
rev = {}
for cp, name in cmap.items():
    rev.setdefault(name, []).append(cp)
for nm in ["space", "beh", "alef", "meem"]:
    if nm in rev:
        print(f"  {nm}: {[hex(c) for c in rev[nm]]}")
print("sample glyph order slice:", order[:10], "...", order[1900:1910])
doc.close()
