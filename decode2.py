import re, io, sys
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\decoded2.txt"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()

name2uni = {}
for cp, nm in ft.getBestCmap().items():
    name2uni.setdefault(nm, []).append(chr(cp))
name2uni = {k: "".join(v) for k, v in name2uni.items()}

# ligature inversions only (type 4), plus type 8/7 wrappers
lig_cands = {}   # output name -> list of component tuples


def collect(sub):
    if hasattr(sub, "ExtSubTable"):
        collect(sub.ExtSubTable)
        return
    if hasattr(sub, "ligatures"):
        for first, ligs in sub.ligatures.items():
            for lig in ligs:
                comps = tuple([first] + list(lig.Component))
                lig_cands.setdefault(lig.LigGlyph, []).append(comps)


for lookup in ft["GSUB"].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        try:
            collect(sub)
        except Exception:
            pass

print("output glyphs with ligature inversions:", len(lig_cands))
print("multi-candidate outputs:",
      sum(1 for v in lig_cands.values() if len(v) > 1))

cache = {}


def resolve_name(nm, depth=0):
    if nm in name2uni:
        return name2uni[nm]
    if depth < 4 and nm in lig_cands:
        best = None
        for comps in lig_cands[nm]:
            parts = [resolve_name(c, depth + 1) for c in comps]
            if all(p is not None for p in parts):
                s = "".join(parts)
                if best is None or len(s) < len(best):
                    best = s
        return best
    return None


def resolve_gid(gid):
    if gid not in cache:
        cache[gid] = resolve_name(order[gid]) if 0 <= gid < len(order) else None
    return cache[gid]


def build_font_map():
    fmap = {}
    xrefs = set()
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
        encobj = doc.xref_object(int(cm.group(1)))
        dm = re.search(r"/Differences\s*\[(.*?)\]", encobj, re.S)
        if not dm:
            continue
        table, code = {}, 0
        for tok in dm.group(1).split():
            if tok.startswith("/"):
                nm = tok[1:]
                gid = None
                if nm.startswith(".notdef") and nm[7:].isdigit():
                    gid = int(nm[7:])
                elif nm.startswith("g") and nm[1:].isdigit():
                    gid = int(nm[1:])
                if gid is not None:
                    table[code] = gid
                code += 1
            elif tok.isdigit():
                code = int(tok)
        fmap[base] = table
    return fmap


FMAP = build_font_map()
stats = {"ok": 0, "miss": 0}
missed = {}


def decode_page(pno):
    out_lines = []
    for span in doc[pno].get_texttrace():
        table = FMAP.get(span.get("font", ""))
        if not table:
            continue
        buf = []
        for uni, code, origin, bbox in span.get("chars", []):
            gid = table.get(code)
            if gid is None:
                buf.append("?")
                continue
            t = resolve_gid(gid)
            if t is None:
                buf.append("?")
                stats["miss"] += 1
                missed[gid] = missed.get(gid, 0) + 1
            else:
                buf.append(t)
                stats["ok"] += 1
        s = "".join(buf)
        if s.strip():
            out_lines.append((round(span["bbox"][1], 1), round(span["bbox"][0], 1), s))
    return out_lines


with open(OUT, "w", encoding="utf-8") as fh:
    for pno in (9, 16):
        lines = decode_page(pno)
        lines.sort(key=lambda t: (t[0], -t[1]))
        fh.write(f"\n########## PDF page {pno+1}  ({len(lines)} spans)\n")
        for y, x, s in lines:
            fh.write(f"{y:7.1f} {x:7.1f}  {s}\n")
    fh.write(f"\nstats ok={stats['ok']} miss={stats['miss']}\n")
    fh.write(f"top missed: {sorted(missed.items(), key=lambda kv: -kv[1])[:15]}\n")
print("wrote", OUT, stats)
doc.close()
