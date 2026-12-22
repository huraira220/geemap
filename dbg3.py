import re
import pymupdf

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
doc = pymupdf.open(PDF)
print(doc.xref_object(1239)[:600])


def parse_differences(encobj):
    dm = re.search(r"/Differences\s*\[(.*?)\]", encobj, re.S)
    if not dm:
        print("   no /Differences in:", encobj[:120])
        return {}
    table, code = {}, 0
    for tok in dm.group(1).split():
        if tok.startswith("/"):
            table[code] = tok[1:]
            code += 1
        elif re.match(r"^-?\d+$", tok):
            code = int(tok)
    return table


for f in doc.get_page_fonts(9, full=True):
    obj = doc.xref_object(f[0])
    m = re.search(r"/BaseFont\s*/([^\s/>\]]+)", obj)
    cm = re.search(r"/Encoding\s+(\d+)\s+0\s+R", obj)
    print("\nfont", f[0], "base", m.group(1) if m else None, "enc", cm.group(1) if cm else None)
    if m and cm:
        d = parse_differences(doc.xref_object(int(cm.group(1))))
        print("   diffs", len(d), "code17 =", d.get(17))
doc.close()
