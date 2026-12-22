import os, time
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import torch
torch.set_num_threads(1)
import cv2
cv2.setNumThreads(1)
import easyocr
from PIL import Image

IMG = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\spread\p0100_300.png"
crop = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_crop.png"
im = Image.open(IMG)
w, h = im.size
print("spread size", im.size)
im.crop((w // 2, 0, w, h)).save(crop)
print("crop", Image.open(crop).size)

t = time.time()
r = easyocr.Reader(["ur"], gpu=False, verbose=False)
print(f"reader load {time.time()-t:.1f}s")

for k in range(2):
    t = time.time()
    res = r.readtext(crop, detail=0, paragraph=True, width_ths=0.6)
    print(f"pass {k}: {time.time()-t:.1f}s  lines={len(res)}  chars={sum(len(x) for x in res)}")
