import fitz, os
p = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
d = fitz.open(p)
pg = d[9]
print("page rect:", pg.rect)
print("images on page:", len(pg.get_images(full=True)))
print("drawings:", len(pg.get_drawings()))
pix = pg.get_pixmap(matrix=fitz.Matrix(300/72, 300/72), colorspace=fitz.csGRAY)
out = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\images\test_p10.png"
os.makedirs(os.path.dirname(out), exist_ok=True)
pix.save(out)
print("saved", pix.width, "x", pix.height, os.path.getsize(out))
