import re
import pymupdf

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
doc = pymupdf.open(PDF)

fonts = {}
for pno in range(len(doc)):
    for f in doc.get_page_fonts(pno, full=True):
        fonts[f[0]] = f

print("total font xrefs:", len(fonts))
both, enc_only, tou_only = [], [], []
for xref in sorted(fonts):
    obj = doc.xref_object(xref)
    has_e = "/Encoding" in obj
    has_t = "/ToUnicode" in obj
    if has_e and has_t:
        both.append(xref)
    elif has_e:
        enc_only.append(xref)
    elif has_t:
        tou_only.append(xref)

print("both:", both)
print("encoding only:", enc_only[:10], "...")
print("tounicode only:", tou_only[:10])

for xref in both[:3]:
    print("\n-----", xref, "-----")
    print(doc.xref_object(xref)[:700])

doc.close()
