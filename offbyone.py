import re
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\offbyone.txt"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
name2idx = {n: i for i, n in enumerate(order)}

name2uni = {}
for cp, nm in ft.getBestCmap().items():
    cur = name2uni.get(nm)
    if cur is None or (cp >= 0x600 and (cur < 0x600 or cp > cur)):
        name2uni[nm] = cp

# gather all fonts of the doc: xref -> info
fonts = {}
for pno in range(len(doc)):
    for f in doc.get_page_fonts(pno, full=True):
        fonts[f[0]] = f

lines = []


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


def parse_tounicode(stream):
    m = {}
    for a, b in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", stream):
        m[int(a, 16)] = int(b, 16)
    for lo, hi, base in re.findall(
            r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", stream):
        lo, hi, base = int(lo, 16), int(hi, 16), int(base, 16)
        for k in range(lo, hi + 1):
            m[k] = base + (k - lo)
    return m


for xref in sorted(fonts):
    obj = doc.xref_object(xref)
    bm = re.search(r"/BaseFont\s*/([^\s/>\]]+)", obj)
    if not bm:
        continue
    base = bm.group(1)
    em = re.search(r"/Encoding\s+(\d+)\s+0\s+R", obj)
    tm = re.search(r"/ToUnicode\s+(\d+)\s+0\s+R", obj)
    if not (em and tm):
        continue
    diffs = parse_differences(doc.xref_object(int(em.group(1))))
    tou = parse_tounicode(doc.xref_stream(int(tm.group(1))).decode("latin-1"))
    if not diffs or not tou:
        continue
    lines.append(f"\n===== {base} xref={xref}  diffs={len(diffs)} tounicode={len(tou)}")
    hit_minus = hit_plus = hit_plain = total = 0
    for code, uni in sorted(tou.items()):
        nm = diffs.get(code)
        if nm is None:
            continue
        want = chr(uni) if uni != 0xFFFD else None
        if want is None or not want.strip():
            continue
        idx = name2idx.get(nm)
        cm = chr(name2uni[name2idx[nm]]) if nm in name2uni else None
        total += 1
        if cm == want:
            hit_plain += 1
        if idx is not None and 0 <= idx - 1 < len(order):
            c2 = name2uni.get(order[idx - 1])
            if c2 is not None and chr(c2) == want:
                hit_minus += 1
        if idx is not None and 0 <= idx + 1 < len(order):
            c3 = name2uni.get(order[idx + 1])
            if c3 is not None and chr(c3) == want:
                hit_plus += 1
        if total <= 12:
            prev = order[idx - 1] if idx and idx > 0 else "-"
            nxt = order[idx + 1] if idx is not None and idx + 1 < len(order) else "-"
            lines.append(f"  code={code:4d} name={nm:<14} idx={idx} "
                         f"cmap(name)={cm!r} cmap(-1:{prev})={name2uni.get(prev)!r} "
                         f"cmap(+1:{nxt})={name2uni.get(nxt)!r} truth={want!r}")
    lines.append(f"  -> matched: plain={hit_plain}  idx-1={hit_minus}  idx+1={hit_plus}  of {total}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("wrote", OUT)
doc.close()
