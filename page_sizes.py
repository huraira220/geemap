import pymupdf
from collections import Counter

PDF = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
doc = pymupdf.open(PDF)
sizes = []
for i, pg in enumerate(doc, 1):
    r = pg.rect
    sizes.append((round(r.width), round(r.height), pg.rotation))
    if round(r.width) != 1191 or round(r.height) != 842:
        print(f"page {i}: {round(r.width)}x{round(r.height)} rot={pg.rotation}  images={len(pg.get_images())}")
print("size histogram:", Counter(sizes).most_common())
doc.close()
