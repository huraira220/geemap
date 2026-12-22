import pymupdf, io, os, glob
from fontTools.cffLib import CFFFontSet

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
doc = pymupdf.open(PDF)

print("=== Encoding dict for TT18o00 (xref 1235) ===")
print(doc.xref_object(1235)[:1500])

print("\n=== Encoding dict for TT18o01 (xref 1247) ===")
print(doc.xref_object(1247)[:800])


def glyph_names(xref):
    name, ext, typ, buf = doc.extract_font(xref)
    cff = CFFFontSet()
    cff.decompile(io.BytesIO(buf), None)
    return list(cff[cff.fontNames[0]].CharStrings.keys())


a = glyph_names(1239)   # TT18o00
b = glyph_names(1246)   # TT18o01
sa, sb = set(a), set(b)
print(f"\nTT18o00 glyphs={len(a)}  TT18o01 glyphs={len(b)}  shared={len(sa & sb)}")
print("shared sample:", sorted(sa & sb)[:20])
print("\nTT18o00 names (non-notdef):", [n for n in a if not n.startswith('.notdef')][:20])
print("\nTT18o01 names (non-notdef):", [n for n in b if not n.startswith('.notdef')][:20])

print("\n=== local fonts matching nastaliq/nastaleeq ===")
for d in (r"C:\Windows\Fonts", os.path.expanduser(r"~\AppData\Local\Microsoft\Windows\Fonts")):
    if os.path.isdir(d):
        for f in glob.glob(os.path.join(d, "*")):
            if any(k in os.path.basename(f).lower() for k in ("nastal", "nastale", "jameel", "noori")):
                print("  ", f)
doc.close()

