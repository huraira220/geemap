import os, sys, time
os.environ['OMP_THREAD_LIMIT'] = '1'
import pytesseract
from PIL import Image

TESS = r"C:\Users\LENOVO\Documents\Default Project\tessenv\Library\bin\tesseract.exe"
if not os.path.exists(TESS):
    TESS = r"C:\Users\LENOVO\Documents\Default Project\tesseract\Library\bin\tesseract.exe"
pytesseract.pytesseract.tesseract_cmd = TESS
os.environ['TESSDATA_PREFIX'] = r"C:\Users\LENOVO\Documents\Default Project\tessdata"

print("exe:", TESS, flush=True)
print("version:", pytesseract.get_tesseract_version(), flush=True)
print("langs:", pytesseract.get_languages(config=''), flush=True)

img = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\images\bench_right.png"
t = time.time()
txt = pytesseract.image_to_string(img, lang='urd', config='--psm 3')
dt = time.time() - t
out = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\tess_sample.txt"
with open(out, 'w', encoding='utf-8') as f:
    f.write(txt)
print(f"time {dt:.1f}s chars {len(txt)} -> {out}", flush=True)
