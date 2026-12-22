import re
from fontTools.ttLib import TTFont

FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\glyphinfo.txt"
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
glyf = ft["glyf"]
hmtx = ft["hmtx"]
upem = ft["head"].unitsPerEm

name2uni = {}
for cp, nm in ft.getBestCmap().items():
    cur = name2uni.get(nm)
    if cur is None or (cp >= 0x600 and (cur < 0x600 or cp > cur)):
        name2uni[nm] = cp

lines = [f"unitsPerEm={upem}"]
for gid in (2, 3, 218, 8268, 11806, 17985, 18664, 19386):
    nm = order[gid]
    g = glyf[nm]
    ncont = getattr(g, "numberOfContours", None)
    adv, lsb = hmtx[nm]
    bb = (g.xMin, g.yMin, g.xMax, g.yMax) if ncont else None
    lines.append(f"gid={gid:6d} {nm:<16} contours={ncont} adv={adv} "
                 f"cmap={chr(name2uni[nm]) if nm in name2uni else None!r} bbox={bb}")

# resolution chains of the components of the top glyph
lig, single = {}, {}
for lookup in ft["GSUB"].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        s = getattr(sub, "ExtSubTable", sub)
        if hasattr(s, "mapping") and isinstance(s.mapping, dict):
            for a, b in s.mapping.items():
                if isinstance(b, str):
                    single.setdefault(b, []).append(a)
        if hasattr(s, "ligatures"):
            for first, ligs in s.ligatures.items():
                for lg in ligs:
                    lig.setdefault(lg.LigGlyph, []).append(tuple([first] + list(lg.Component)))

lines.append("\n--- chains for components of gid 18664 ---")
for nm in (".notdef549", ".notdef580", ".notdef569", ".notdef564", ".notdef568", ".notdef501"):
    g = glyf[nm]
    ncont = getattr(g, "numberOfContours", None)
    adv, _ = hmtx[nm]
    lines.append(f"{nm:<16} contours={ncont} adv={adv} cmap={name2uni.get(nm)} "
                 f"single_in={single.get(nm)} lig_out_cand={lig.get(nm)}")
    # what does single_in point to, and what is that?
    for src in (single.get(nm) or [])[:4]:
        lines.append(f"    <- {src}: cmap={name2uni.get(src)} "
                     f"contours={getattr(glyf[src], 'numberOfContours', None)} "
                     f"adv={hmtx[src][0]}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("wrote", OUT)
