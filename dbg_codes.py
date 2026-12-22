import re, collections
import pymupdf

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
doc = pymupdf.open(PDF)

print("page10 fonts:")
for f in doc.get_page_fonts(9, full=True):
    print("  ", f[0], f[3], f[4], f[5])

spans = doc[9].get_texttrace()
print("spans", len(spans))
fnames = collections.Counter(s.get("font") for s in spans)
print("fonts used:", fnames)

codes = collections.Counter()
for s in spans:
    for c in s.get("chars", []):
        codes[c[1]] += 1
print("distinct codes:", len(codes))
print("top codes:", codes.most_common(10))
doc.close()
