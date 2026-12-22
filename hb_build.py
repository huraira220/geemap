"""Build gid -> Unicode text map by shaping probes with HarfBuzz using the
exact font the PDF embeds, then decode the PDF text layer with it."""
import sys, re, collections
import pymupdf
import uharfbuzz as hb
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\hb_map.txt"

fontdata = open(FONTPATH, "rb").read()
face = hb.Face(fontdata)
font = hb.Font(face)
upem = face.upem
font.scale = (upem, upem)

ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
name2idx = {n: i for i, n in enumerate(order)}
NG = len(order)


def shape(text):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    infos, pos = buf.glyph_infos, buf.glyph_positions
    return [(infos[i].codepoint, infos[i].cluster, pos[i].x_advance) for i in range(len(infos))]


gid2text = {}


def register(text):
    infos = shape(text)
    n = len(text)
    cl = sorted({i[1] for i in infos})
    bounds = {c: (cl[k + 1] if k + 1 < len(cl) else n) for k, c in enumerate(cl)}
    for gid, cluster, adv in infos:
        hi = bounds.get(cluster, n)
        piece = text[cluster:hi]
        if not piece:
            continue
        cur = gid2text.get(gid)
        if cur is None or len(piece) < len(cur):
            gid2text[gid] = piece


# ---- probes -------------------------------------------------------------
single = [chr(c) for c in range(0x0600, 0x0700)]
single += [chr(c) for c in range(0x20, 0x7F)]

CORE = "اآبپتٹثجچحخدڈذرڑزژسشصضطظعغفقکگلمنںوہھءیےئؤر"
CORE = "".join(dict.fromkeys(CORE))
print("core letters:", len(CORE))

for ch in single:
    register(ch)

pairs = 0
for a in CORE:
    for b in CORE:
        register(a + b)
        pairs += 1

print("single ok, pairs:", pairs)

# ---- word-level probe: real Urdu function words (catch long ligatures) --
WORDS = [
    "ہے", "ہیں", "تھا", "تھی", "تھے", "نے", "کو", "کے", "کی", "کا", "میں", "سے",
    "اور", "وہ", "یہ", "پر", "بھی", "نہیں", "ہوا", "ہوئی", "کر", "کیا", "کرنے",
    "لیے", "ساتھ", "اب", "پھر", "جب", "تب", "کیوں", "کیسے", "کہ", "کچھ", "بہت",
    "ان", "اس", "اپنے", "اپنی", "رہا", "رہی", "رہے", "گیا", "گئی", "گئے",
    "اللہ", "لا", "کتاب", "آدمی", "لڑکا", "لڑکی", "بات", "دن", "رات",
]
for w in WORDS:
    register(w)

with open(OUT, "w", encoding="utf-8") as f:
    f.write(f"mapped gids: {len(gid2text)}\n")
    for gid in sorted(gid2text):
        f.write(f"{gid:6d} {order[gid]:<16} -> {gid2text[gid]!r}\n")
print("mapped gids:", len(gid2text))

# ---- decode a page ------------------------------------------------------
doc = pymupdf.open(PDF)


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
        return g if 0 <= g < NG else None
    if nm.startswith(".notdef") and nm[7:].isdigit():
        g = int(nm[7:]) - 1
        return g if 0 <= g < NG else None
    return name2idx.get(nm)


FMAP = {}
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
    diffs = parse_differences(doc.xref_object(int(cm.group(1))))
    if diffs:
        FMAP[base] = {c: name_to_gid(n) for c, n in diffs.items()}

stats = collections.Counter()
missed = collections.Counter()


def decode_page(pno):
    out = []
    for span in doc[pno].get_texttrace():
        table = FMAP.get(span.get("font", ""))
        if not table:
            continue
        buf = []
        for uni, code, origin, bbox in span.get("chars", []):
            gid = table.get(code)
            t = gid2text.get(gid) if gid is not None else None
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
            out.append((round(span["bbox"][1], 1), round(span["bbox"][0], 1), s))
    return out


with open(r"C:\Users\LENOVO\Documents\Default Project\ocr_work\hb_decode.txt", "w", encoding="utf-8") as fh:
    for pno in (9,):
        lines = decode_page(pno)
        lines.sort(key=lambda t: (t[0], -t[1]))
        fh.write(f"########## PDF page {pno+1}  spans={len(lines)}\n")
        for y, x, s in lines:
            fh.write(f"{y:7.1f} {x:7.1f}  {s}\n")
    fh.write(f"\nstats {dict(stats)}\n")
    fh.write("top missed gids: " + repr([(g, order[g], n) for g, n in missed.most_common(12)]) + "\n")

print("stats", dict(stats))
doc.close()
