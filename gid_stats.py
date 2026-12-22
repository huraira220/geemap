import re, collections
import pymupdf

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\gid_stats.txt"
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
        return int(nm[7:])
    return None


doc = pymupdf.open(PDF)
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

freq = collections.Counter()
pages = list(range(1, len(doc), 4))
chars = 0
for pno in pages:
    for span in doc[pno].get_texttrace():
        t = FMAP.get(span.get("font", ""))
        if not t:
            continue
        for uni, code, origin, bbox in span.get("chars", []):
            g = t.get(code)
            if g is not None:
                freq[g] += 1
                chars += 1

total = sum(freq.values())
cum = 0
lines = [f"sampled pages={len(pages)}  chars={chars}  distinct_gids={len(freq)}"]
for k, (g, n) in enumerate(freq.most_common(), 1):
    cum += n
    if k <= 400:
        lines.append(f"{k:4d} gid={g:6d} count={n:6d} cum={cum*100.0/total:6.2f}%")
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("distinct gids:", len(freq), "chars:", chars)
doc.close()
