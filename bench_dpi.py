import os, time
os.environ["OMP_THREAD_LIMIT"] = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pymupdf
from PIL import Image
import easyocr

PDF = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
PAGE = 17
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work"

t = time.time()
reader = easyocr.Reader(["ur"], gpu=False, verbose=False)
print(f"reader load {time.time()-t:.1f}s", flush=True)

doc = pymupdf.open(PDF)
pg = doc[PAGE - 1]

for dpi in (200, 300):
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72), colorspace=pymupdf.csGRAY)
    im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    w, h = im.size
    crop = im.crop((w // 2, 0, w, h))
    cp = os.path.join(OUT, f"bench_crop_{dpi}.png")
    crop.save(cp)
    t = time.time()
    res = reader.readtext(cp, detail=0, paragraph=True, width_ths=0.6)
    dt = time.time() - t
    txt = "\n".join(res)
    p = os.path.join(OUT, f"bench_{dpi}.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(txt)
    print(f"dpi={dpi} size={crop.size} time={dt:.1f}s lines={len(res)} chars={len(txt)}", flush=True)

doc.close()
