import re
from fontTools.ttLib import TTFont

FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
hmtx = ft["hmtx"]
glyf = ft["glyf"]

name2uni = {}
for cp, nm in ft.getBestCmap().items():
    cur = name2uni.get(nm)
    if cur is None or (cp >= 0x600 and (cur < 0x600 or cp > cur)):
        name2uni[nm] = cp

lig_cands, single_out = {}, {}
for lookup in ft["GSUB"].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        s = getattr(sub, "ExtSubTable", sub)
        mp = getattr(s, "mapping", None)
        if isinstance(mp, dict):
            for a, b in mp.items():
                if isinstance(b, str):
                    single_out.setdefault(b, []).append(a)
        ligs = getattr(s, "ligatures", None)
        if isinstance(ligs, dict):
            for first, lst in ligs.items():
                for lg in lst:
                    lig_cands.setdefault(lg.LigGlyph, []).append(tuple([first] + list(lg.Component)))


def info(nm):
    adv, lsb = hmtx[nm]
    g = glyf[nm]
    n = getattr(g, "numberOfContours", 0)
    w = g.xMax - g.xMin if n else 0
    return f"{nm}({name2uni.get(nm) and chr(name2uni[nm])}) adv={adv} ink={w}"


for gid in (18664, 8268, 11806, 17985, 19386):
    nm = order[gid]
    adv, _ = hmtx[nm]
    g = glyf[nm]
    ink = g.xMax - g.xMin if getattr(g, "numberOfContours", 0) else 0
    print(f"\n=== gid {gid} {nm} adv={adv} ink={ink}")
    for comps in lig_cands.get(nm, [])[:3]:
        tot = sum(hmtx[c][0] for c in comps)
        print(f"  cand {' + '.join(info(c) for c in comps)}")
        print(f"    sum_adv={tot}  delta={tot - adv}")
