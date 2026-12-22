import re
import pymupdf
from fontTools.ttLib import TTFont

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
FONTPATH = r"C:\Windows\Fonts\Jameel Noori Nastaleeq.ttf"

doc = pymupdf.open(PDF)
ft = TTFont(FONTPATH, fontNumber=0)
order = ft.getGlyphOrder()
name2idx = {n: i for i, n in enumerate(order)}
print("glyph order len", len(order), "unique names", len(name2idx))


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


def parse_tounicode(s):
    m = {}
    for a, b, c in re.findall(
            r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", s):
        lo, hi, base = int(a, 16), int(b, 16), int(c, 16)
        for k in range(lo, hi + 1):
            m[k] = base + (k - lo)
    for a, b in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", s):
        m.setdefault(int(a, 16), int(b, 16))
    return m


print("=== font 1234 (TT16o00) ===")
diffs = parse_differences(doc.xref_object(1231))
tou = parse_tounicode(doc.xref_stream(1158).decode("latin-1"))
print("diffs:", diffs)
print("tou:", {k: hex(v) for k, v in sorted(tou.items())})
for code, uni in sorted(tou.items()):
    nm = diffs.get(code)
    if nm is None:
        continue
    idx = name2idx.get(nm)
    print(f"  code={code} name={nm!r} idx={idx} "
          f"o[idx]={order[idx] if idx is not None else None!r} "
          f"o[idx-1]={order[idx-1] if idx else None!r} want={chr(uni)!r}")
doc.close()
