import re
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\validate.txt"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()

name2uni = {}
for cp, nm in ft.getBestCmap().items():
    name2uni.setdefault(nm, []).append(chr(cp))
name2uni = {k: "".join(v) for k, v in name2uni.items()}

lig_cands, single_out = {}, {}


def collect(sub):
    if hasattr(sub, "ExtSubTable"):
        collect(sub.ExtSubTable)
        return
    if hasattr(sub, "mapping") and isinstance(sub.mapping, dict):
        for a, b in sub.mapping.items():
            if isinstance(b, str):
                single_out.setdefault(b, []).append(a)
    if hasattr(sub, "ligatures"):
        for first, ligs in sub.ligatures.items():
            for lig in ligs:
                lig_cands.setdefault(lig.LigGlyph, []).append(tuple([first] + list(lig.Component)))


for lookup in ft["GSUB"].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        try:
            collect(sub)
        except Exception:
            pass


def resolve_direct(nm, depth=0):
    """cmap + ligature inverse only"""
    if nm in name2uni:
        return name2uni[nm]
    if depth < 5 and nm in lig_cands:
        for comps in lig_cands[nm]:
            parts = [resolve_direct(c, depth + 1) for c in comps]
            if all(p is not None for p in parts):
                return "".join(parts)
    return None


def resolve_single(nm, depth=0):
    """cmap + ligature + single-substitution inverse"""
    if nm in name2uni:
        return name2uni[nm]
    if depth > 5:
        return None
    if nm in lig_cands:
        for comps in lig_cands[nm]:
            parts = [resolve_single(c, depth + 1) for c in comps]
            if all(p is not None for p in parts):
                return "".join(parts)
    for src in single_out.get(nm, [])[:3]:
        r = resolve_single(src, depth + 1)
        if r:
            return r
    return None


s = doc.xref_stream(5).decode("latin-1")
truth = {}
for a, b in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", s):
    cid, uni = int(a, 16), int(b, 16)
    if uni != 0xFFFD:
        truth[cid] = chr(uni)

lines = []
okd = oks = 0
for gid, want in sorted(truth.items()):
    nm = order[gid]
    d = resolve_direct(nm)
    sg = resolve_single(nm)
    okd += (d == want)
    oks += (sg == want)
    lines.append(f"{gid:6d} {nm:<16} direct={d!r:<12} single={sg!r:<12} truth={want!r}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
    f.write(f"\n\ndirect correct: {okd}/{len(truth)}   single correct: {oks}/{len(truth)}\n")
    f.write(f"lig outputs: {len(lig_cands)}  single outs: {len(single_out)}\n")
print("wrote", OUT)
doc.close()
