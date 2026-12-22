import pymupdf
from PIL import Image

PDF = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\p10_right.png"

doc = pymupdf.open(PDF)
pg = doc[9]
r = pg.rect
print("page rect", r, "rotation", pg.rotation)
pix = pg.get_pixmap(dpi=140, colorspace=pymupdf.csGRAY)
pix.save(OUT)
im = Image.open(OUT)
print("size", im.size)
# right half (earlier book page in RTL)
w, h = im.size
im.crop((w // 2, 0, w, h)).save(OUT)
print("cropped", Image.open(OUT).size)
doc.close()
