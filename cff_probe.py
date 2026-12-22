import pymupdf, io
from fontTools.cffLib import CFFFontSet

PDF = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
doc = pymupdf.open(PDF)

for xref in (1239, 1246, 1233, 1234):
    print(f"\n=== xref {xref} ===")
    try:
        info = doc.extract_font(xref)
        print("  extract:", info[0], info[1], info[2], "bytes:", len(info[3]))
        name, ext, typ, buf = info
        print("  object:", doc.xref_object(xref)[:300].replace("\n", " "))
        if ext in ("cff", "otf", "ttf"):
            try:
                cff = CFFFontSet()
                cff.decompile(io.BytesIO(buf), None)
                fname = cff.fontNames[0]
                top = cff[fname]
                cs = top.CharStrings
                names = list(cs.keys())
                print(f"  glyphs: {len(names)}")
                print("  first 40 names:", names[:40])
            except Exception as e:
                print("  cff parse failed:", type(e).__name__, e)
    except Exception as e:
        print("  err", type(e).__name__, e)

doc.close()
