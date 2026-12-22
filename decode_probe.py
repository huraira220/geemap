"""Probe: decode the PDF text layer exactly, using the installed
Jameel Noori Nastaleeq font to turn glyph ids back into Unicode."""
import re
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
num_glyphs = len(order)

# ---------------------------------------------------------------- cmap
name2uni = {}
for cp, name in ft.getBestCmap().items():
    name2uni.setdefault(name, []).append(chr(cp))
name2uni = {k: "".join(v) for k, v in name2uni.items()}

# ---------------------------------------------------------------- GSUB
lig_out = {}      # out glyph name -> tuple(component names)
single_out = {}   # out glyph name -> in glyph name
multi_out = {}    # out glyph name -> tuple(in glyph names)


def collect(sub):
    lt = getattr(sub, "LookupType", None)
    if lt == 7 or hasattr(sub, "ExtSubTable"):
        collect(sub.ExtSubTable)
        return
    if hasattr(sub, "mapping") and isinstance(sub.mapping, dict):
        for a, b in sub.mapping.items():
            if isinstance(b, list):
                multi_out.setdefault(b[0] if len(b) == 1 else b[0], tuple(b))
            else:
                single_out.setdefault(b, a)
    if hasattr(sub, "ligatures"):
        for first, ligs in sub.ligatures.items():
            for lig in ligs:
                lig_out.setdefault(lig.LigGlyph, tuple([first] + list(lig.Component)))


for lookup in ft["GSUB"].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        try:
            collect(sub)
        except Exception:
            pass

print(f"glyphs={num_glyphs} cmap={len(name2uni)} ligatures={len(lig_out)} "
      f"single={len(single_out)} multi={len(multi_out)}")

# ------------------------------------------------- resolve GID -> text
cache = {}


def resolve_name(name, depth=0):
    if name in name2uni:
        return name2uni[name]
    if depth > 6:
        return None
    if name in single_out:
        return resolve_name(single_out[name], depth + 1)
    if name in lig_out:
        parts = [resolve_name(p, depth + 1) for p in lig_out[name]]
        if all(p is not None for p in parts):
            return "".join(parts)
    if name in multi_out:
        parts = [resolve_name(p, depth + 1) for p in multi_out[name]]
        if all(p is not None for p in parts):
            return "".join(parts)
    return None


def resolve_gid(gid):
    if gid in cache:
        return cache[gid]
    r = None
    if 0 <= gid < num_glyphs:
        r = resolve_name(order[gid])
    cache[gid] = r
    return r


# --------------------------------------------------- PDF font -> code->gid
def build_font_map():
    fmap = {}
    xrefs = set()
    for pno in range(len(doc)):
        for f in doc.get_page_fonts(pno, full=True):
            xrefs.add(f[0])
    for xref in xrefs:
        obj = doc.xref_object(xref)
        m = re.search(r"/BaseFont\s*/([^\s/>\]]+)", obj)
        if not m:
            continue
        base = m.group(1).split("+")[-1]
        cm = re.search(r"/Encoding\s+(\d+)\s+0\s+R", obj)
        if not cm:
            continue
        encobj = doc.xref_object(int(cm.group(1)))
        dm = re.search(r"/Differences\s*\[(.*?)\]", encobj, re.S)
        if not dm:
            continue
        body = dm.group(1)
        table = {}
        code = 0
        for tok in body.split():
            if tok.startswith("/"):
                name = tok[1:]
                gid = None
                if name.startswith(".notdef"):
                    tail = name[len(".notdef"):]
                    if tail.isdigit():
                        gid = int(tail)
                elif name.startswith("g") and name[1:].isdigit():
                    gid = int(name[1:])
                if gid is not None:
                    table[code] = gid
                code += 1
            elif tok.isdigit():
                code = int(tok)
        fmap[base] = table
    return fmap


FMAP = build_font_map()
print("fonts with Differences:", len(FMAP))
print("codes per font:", {k: len(v) for k, v in list(FMAP.items())[:6]})

# ---------------------------------------------------------------- decode
stats = {"ok": 0, "miss": 0}
missed = {}


def decode_page(pno):
    lines = []
    for span in doc[pno].get_texttrace():
        fname = span.get("font", "")
        table = FMAP.get(fname)
        if table is None:
            continue
        chars = span.get("chars", [])
        out = []
        for unicode_val, code, origin, bbox in chars:
            gid = table.get(code)
            if gid is None:
                out.append("?")
                continue
            txt = resolve_gid(gid)
            if txt is None:
                out.append("?")
                stats["miss"] += 1
                missed[gid] = missed.get(gid, 0) + 1
            else:
                out.append(txt)
                stats["ok"] += 1
        s = "".join(out)
        if s.strip():
            y = round(span["bbox"][1], 1)
            lines.append((y, span["bbox"][0], s))
    return lines


pg = decode_page(9)
pg.sort(key=lambda t: (t[0], -t[1]))
outp = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\decoded_p10.txt"
with open(outp, "w", encoding="utf-8") as fh:
    for y, x, s in pg:
        fh.write(f"{y:7.1f} {x:7.1f}  {s}\n")
print("wrote", outp)
if missed:
    print("most frequent unresolved gids:", sorted(missed.items(), key=lambda kv: -kv[1])[:10])
doc.close()
