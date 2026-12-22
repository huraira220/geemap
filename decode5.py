import re, collections, sys
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\decoded5.txt"
PAGES = [9]

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
NG = len(order)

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

resolved = {}


def resolve(nm, depth=0):
    """prefer cmap, then single-substitution chain, then ligature expansion"""
    if nm in name2uni:
        return chr(name2uni[nm])
    if depth > 6:
        return None
    if nm in single_out:
        for src in single_out[nm][:4]:
            r = resolve(src, depth + 1)
            if r:
                return r
    if nm in lig_cands:
        best = None
        for comps in lig_cands[nm]:
            parts = [resolve(c, depth + 1) for c in comps]
            if all(p is not None for p in parts):
                s = "".join(parts)
                if best is None or len(s) < len(best):
                    best = s
        return best
    return None


cache = {}


def gid_text(gid):
    if gid in cache:
        return cache[gid]
    t = resolve(order[gid]) if 0 <= gid < NG else None
    cache[gid] = t
    return t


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


def name_to_gid(nm):
    if nm.startswith("g") and nm[1:].isdigit():
        g = int(nm[1:])
    elif nm.startswith(".notdef") and nm[7:].isdigit():
        g = int(nm[7:])
    else:
        return None
    return g if 0 <= g < NG else None


FMAP = {}
for pno in range(len(doc)):
    for f in doc.get_page_fonts(pno, full=True):
        obj = doc.xref_object(f[0])
        m = re.search(r"/BaseFont\s*/([^\s/>\]]+)", obj)
        cm = re.search(r"/Encoding\s+(\d+)\s+0\s+R", obj)
        if not (m and cm):
            continue
        base = m.group(1).split("+")[-1]
        if base in FMAP:
            continue
        d = parse_differences(doc.xref_object(int(cm.group(1))))
        if d:
            FMAP[base] = {c: name_to_gid(n) for c, n in d.items()}

stats = collections.Counter()
missed = collections.Counter()

with open(OUT, "w", encoding="utf-8") as fh:
    for pno in PAGES:
        rows = []
        for span in doc[pno].get_texttrace():
            table = FMAP.get(span.get("font", ""))
            if not table:
                continue
            buf = []
            for uni, code, origin, bbox in span.get("chars", []):
                gid = table.get(code)
                t = gid_text(gid) if gid is not None else None
                if t:
                    stats["ok"] += 1
                    buf.append(t)
                else:
                    stats["miss"] += 1
                    if gid is not None:
                        missed[gid] += 1
                    buf.append("\uFFFD")
            s = "".join(buf)
            if s.strip():
                rows.append((round(span["bbox"][1], 1), round(span["bbox"][0], 1), s))
        rows.sort(key=lambda t: (t[0], -t[1]))
        fh.write(f"########## PDF page {pno+1}  spans={len(rows)}\n")
        for y, x, s in rows:
            fh.write(f"{y:7.1f} {x:7.1f}  {s}\n")
        fh.flush()

with open(OUT, "a", encoding="utf-8") as fh:
    fh.write(f"\nstats {dict(stats)}\n")
    fh.write("missed: " + repr([(g, order[g], n) for g, n in missed.most_common(10)]) + "\n")
print("done", dict(stats))
doc.close()
