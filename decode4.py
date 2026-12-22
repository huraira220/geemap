"""Decode the PDF text layer exactly: PDF code -> /Differences glyph name ->
glyph id -> Unicode via the installed Jameel Noori Nastaleeq font."""
import re, collections
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\decoded4.txt"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
name2idx = {n: i for i, n in enumerate(order)}
NG = len(order)

name2uni = {}
for cp, nm in ft.getBestCmap().items():
    cur = name2uni.get(nm)
    if cur is None or (cp >= 0x600 and (cur < 0x600 or cp > cur)):
        name2uni[nm] = cp

lig_cands, single_out, multi_out = {}, {}, {}
for lookup in ft["GSUB"].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        s = getattr(sub, "ExtSubTable", sub)
        if hasattr(s, "mapping") and isinstance(s.mapping, dict):
            for a, b in s.mapping.items():
                if isinstance(b, list):
                    multi_out.setdefault(b[0], []).append(tuple(b))
                elif isinstance(b, str):
                    single_out.setdefault(b, []).append(a)
        if hasattr(s, "ligatures"):
            for first, ligs in s.ligatures.items():
                for lg in ligs:
                    lig_cands.setdefault(lg.LigGlyph, []).append(tuple([first] + list(lg.Component)))

cache = {}
branch = collections.Counter()


def resolve(nm, depth=0):
    r = None
    br = "MISS"
    if nm in name2uni:
        r, br = chr(name2uni[nm]), "cmap"
    elif depth < 8 and nm in lig_cands:
        for comps in lig_cands[nm]:
            parts = [resolve(c, depth + 1) for c in comps]
            if all(p is not None for p in parts):
                r, br = "".join(parts), "lig"
                break
    elif depth < 8 and nm in single_out:
        for src in single_out[nm][:6]:
            sub = resolve(src, depth + 1)
            if sub is not None:
                r, br = sub, "single"
                break
    elif depth < 8 and nm in multi_out:
        for comps in multi_out[nm]:
            parts = [resolve(c, depth + 1) for c in comps]
            if all(p is not None for p in parts):
                r, br = "".join(parts), "multi"
                break
    if depth == 0:
        branch[br] += 1
    return r


def resolve_gid(gid):
    if gid not in cache:
        cache[gid] = resolve(order[gid]) if 0 <= gid < NG else None
    return cache[gid]


def name_to_gid(nm):
    if nm.startswith("g") and nm[1:].isdigit():
        g = int(nm[1:])
        return g if 0 <= g < NG else None
    if nm.startswith(".notdef") and nm[7:].isdigit():
        g = int(nm[7:])
        return g if 0 <= g < NG else None
    return name2idx.get(nm)


def parse_differences(encobj):
    dm = re.search(r"/Differences\s*\[(.*?)\]", encobj, re.S)
    if not dm:
        return {}
    table, code = {}, 0
    for tok in dm.group(1).split():
        if tok.startswith("/"):
            table[code] = tok[1:]
            code += 1
        elif re.match(r"^-?\d+$", tok):
            code = int(tok)
    return table


def build_font_map():
    fmap, xrefs = {}, set()
    for pno in range(len(doc)):
        for f in doc.get_page_fonts(pno, full=True):
            xrefs.add(f[0])
    for xref in xrefs:
        obj = doc.xref_object(xref)
        m = re.search(r"/BaseFont\s*/([^\s/>\]]+)", obj)
        cm = re.search(r"/Encoding\s+(\d+)\s+0\s+R", obj)
        if not (m and cm):
            continue
        base = m.group(1).split("+")[-1]
        diffs = parse_differences(doc.xref_object(int(cm.group(1))))
        if not diffs:
            continue
        table = {}
        for code, nm in diffs.items():
            g = name_to_gid(nm)
            if g is not None:
                table[code] = g
        fmap[base] = table
    return fmap


FMAP = build_font_map()


def decode_page(pno):
    out = []
    for span in doc[pno].get_texttrace():
        table = FMAP.get(span.get("font", ""))
        if not table:
            continue
        buf = []
        for uni, code, origin, bbox in span.get("chars", []):
            gid = table.get(code)
            t = resolve_gid(gid) if gid is not None else None
            buf.append(t if t else "\uFFFD")
        s = "".join(buf)
        if s.strip():
            out.append((round(span["bbox"][1], 1), round(span["bbox"][0], 1), s))
    return out


with open(OUT, "w", encoding="utf-8") as fh:
    for pno in (9, 16):
        lines = decode_page(pno)
        lines.sort(key=lambda t: (t[0], -t[1]))
        fh.write(f"\n########## PDF page {pno+1}  spans={len(lines)}\n")
        for y, x, s in lines:
            fh.write(f"{y:7.1f} {x:7.1f}  {s}\n")
    fh.write(f"\nbranch stats: {dict(branch)}\n")
print("wrote", OUT, dict(branch))
doc.close()
