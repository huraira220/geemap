import re, collections
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\freq.txt"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()

name2uni = {}
for cp, nm in ft.getBestCmap().items():
    cur = name2uni.get(nm)
    if cur is None or (cp >= 0x600 and (cur < 0x600 or cp > cur)):
        name2uni[nm] = cp

lig_cands, single_out = {}, {}
for lookup in ft["GSUB"].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        s = getattr(sub, "ExtSubTable", sub)
        if hasattr(s, "mapping") and isinstance(s.mapping, dict):
            for a, b in s.mapping.items():
                if isinstance(b, str):
                    single_out.setdefault(b, []).append(a)
        if hasattr(s, "ligatures"):
            for first, ligs in s.ligatures.items():
                for lig in ligs:
                    lig_cands.setdefault(lig.LigGlyph, []).append(tuple([first] + list(lig.Component)))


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
        dm = re.search(r"/Differences\s*\[(.*?)\]", doc.xref_object(int(cm.group(1))), re.S)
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

freq = collections.Counter()
for pno in (9, 16, 20, 30):
    for span in doc[pno].get_texttrace():
        table = FMAP.get(span.get("font", ""))
        if not table:
            continue
        for uni, code, origin, bbox in span.get("chars", []):
            gid = table.get(code)
            if gid is not None:
                freq[gid] += 1

lines = []
for gid, n in freq.most_common(12):
    nm = order[gid]
    cm = name2uni.get(nm)
    lc = lig_cands.get(nm)
    so = single_out.get(nm)
    lines.append(f"gid={gid} n={n} name={nm} cmap={chr(cm) if cm else None!r} "
                 f"lig={lc} single_in={so[:2] if so else None}")
    if lc:
        comp = lc[0]
        detail = []
        for c in comp:
            cc = name2uni.get(c)
            detail.append(f"{c}({chr(cc) if cc else '?'})")
        lines.append("     components: " + " ".join(detail))

lines.append(f"\ntotal distinct gids on 4 pages: {len(freq)}")
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("wrote", OUT)
doc.close()
