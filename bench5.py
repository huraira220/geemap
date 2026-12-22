import os, time
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import torch
torch.set_num_threads(1)
import cv2
cv2.setNumThreads(1)
import easyocr
import numpy as np

P = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_s0.33.png"
reader = easyocr.Reader(["ur"], gpu=False, verbose=False)
print("imgH global:", __import__("easyocr.easyocr", fromlist=["imgH"]).imgH)

img = cv2.imread(P, cv2.IMREAD_GRAYSCALE)
print("shape", img.shape)

t = time.time()
hl, fl = reader.detect(P)
print(f"detect {time.time()-t:.1f}s horiz={len(hl[0])} free={len(fl[0])}")

t = time.time()
res = reader.recognize(img, horizontal_list=hl, free_list=fl, detail=1, batch_size=16)
print(f"recognize {time.time()-t:.1f}s boxes={len(res)}")

# single line timing
h, w = img.shape
for k in range(3):
    line = img[100 + k * 60: 160 + k * 60, :]
    p = rf"C:\Users\LENOVO\Documents\Default Project\ocr_work\line{k}.png"
    cv2.imwrite(p, line)
    t = time.time()
    r = reader.readtext(p, detail=0)
    print(f"single line {k}: {time.time()-t:.2f}s chars={sum(len(x) for x in r)}")
