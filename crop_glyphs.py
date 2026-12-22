import re
import pymupdf

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
doc = pymupdf.open(PDF)
pg = doc[9]
rot = pg.rotation_matrix

# rebuild code->gid map for page 10 fonts
NG = 25269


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
        return int(nm[1:])
    if nm.startswith(".notdef") and nm[7:].isdigit():
        return int(nm[7:]) - 1
    return None


FMAP = {}
for f in doc.get_page_fonts(9, full=True):
    obj = doc.xref_object(f[0])
    m = re.search(r"/BaseFont\s*/([^\s/>\]]+)", obj)
    cm = re.search(r"/Encoding\s+(\d+)\s+0\s+R", obj)
    if not (m and cm):
        continue
    base = m.group(1).split("+")[-1]
    d = parse_differences(doc.xref_object(int(cm.group(1))))
    if d:
        FMAP[base] = {c: name_to_gid(n) for c, n in d.items()}

WANT = {18664: [], 8268: [], 11806: [], 17985: [], 19386: []}
for span in pg.get_texttrace():
    table = FMAP.get(span.get("font", ""))
    if not table:
        continue
    for uni, code, origin, bbox in span.get("chars", []):
        gid = table.get(code)
        if gid in WANT and len(WANT[gid]) < 3:
            WANT[gid].append(bbox)

from PIL import Image
pix = pg.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
scale = 200 / 72.0

tiles = []
for gid, boxes in WANT.items():
    for b in boxes:
        r = pymupdf.Rect(b) * rot
        x0, y0, x1, y1 = (r.x0 * scale - 12, r.y0 * scale - 12,
                          r.x1 * scale + 12, r.y1 * scale + 12)
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(im.width, int(x1)), min(im.height, int(y1))
        if x1 > x0 and y1 > y0:
            tiles.append((gid, im.crop((x0, y0, x1, y1))))

print("tiles:", len(tiles))
W = max(t.width for _, t in tiles)
H = max(t.height for _, t in tiles)
sheet = Image.new("L", (W * 4 + 60, H * len(tiles) + 20), 255)
y = 10
for gid, t in tiles:
    sheet.paste(t, (10, y))
    y += H
    del t
sheet.save(r"C:\Users\LENOVO\Documents\Default Project\ocr_work\glyph_crops.png")
print("saved", sheet.size)
doc.close()
