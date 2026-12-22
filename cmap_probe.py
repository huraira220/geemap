import pymupdf, re

PDF = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
doc = pymupdf.open(PDF)


def dump(xref, n=1200, label=""):
    try:
        s = doc.xref_stream(xref).decode("latin-1")
    except Exception as e:
        print(f"--- {label} xref {xref}: ERROR {e}")
        return ""
    print(f"--- {label} xref {xref} ({len(s)} bytes) ---")
    print(s[:n])
    return s


dump(1235, 900, "Encoding of TT18o00 (no ToUnicode)")
dump(1247, 900, "Encoding of TT18o01")
dump(1163, 900, "ToUnicode of TT18o01")
dump(1158, 700, "ToUnicode of TT16o00")
dump(5, 700, "ToUnicode of Jameel-Noori Type0")
doc.close()
