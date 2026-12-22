import os
import pymupdf
from PIL import Image

PDF = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\spread"

print("pymupdf", pymupdf.__doc__)
doc = pymupdf.open(PDF)
print("pages:", len(doc))
for i in (1, 60, 300, 559):
    pg = doc[i - 1]
    print(f"page {i}: rect={pg.rect} rot={pg.rotation}")

pg = doc[59]
for dpi in (200, 300):
    p = os.path.join(OUT, f"p0060_{dpi}.png")
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72), colorspace=pymupdf.csGRAY)
    pix.save(p)
    im = Image.open(p)
    print(f"  dpi={dpi} -> {im.size} {os.path.getsize(p)} bytes")
doc.close()
