import pymupdf, collections, zlib

PDF = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
doc = pymupdf.open(PDF)

for pno in (9, 23, 300):
    print(f"=== page {pno+1} fonts ===")
    for f in doc.get_page_fonts(pno, full=True):
        print("  ", f)

print("\n=== all fonts in doc ===")
seen = {}
for pno in range(len(doc)):
    for f in doc.get_page_fonts(pno, full=False):
        seen[f[3]] = f  # xref -> tuple
for xref, f in list(seen.items())[:20]:
    print("  xref", xref, f)

# inspect one text font object fully
print("\n=== font object dump ===")
for xref in list(seen)[:6]:
    try:
        print(" xref", xref, doc.xref_object(xref, compressed=False)[:600].replace("\n", " "))
    except Exception as e:
        print(" err", e)

# character inventory of the text layer
cnt = collections.Counter()
fnt = collections.Counter()
for pno in range(len(doc)):
    d = doc[pno].get_text("rawdict")
    for b in d["blocks"]:
        for l in b.get("lines", []):
            for s in l.get("spans", []):
                fnt[s["font"]] += len(s.get("chars", []))
                for c in s.get("chars", []):
                    cnt[c["c"]] += 1
print("\n=== fonts used in text layer ===")
for k, v in fnt.most_common(10):
    print(f"  {k!r}: {v}")
print("\n=== distinct characters:", len(cnt))
print([hex(ord(c)) for c, _ in cnt.most_common(40)])
doc.close()
