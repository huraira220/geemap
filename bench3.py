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

P = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_a150_b16.png"
reader = easyocr.Reader(["ur"], gpu=False, verbose=False)

t = time.time()
hl, fl = reader.detect(P, min_size=5, text_threshold=0.7, low_text=0.4, link_threshold=0.4)
dt = time.time() - t
n_boxes = sum(len(x) for x in hl) + sum(len(x) for x in fl)
print(f"detect: {dt:.1f}s  horizontal={sum(len(x) for x in hl)} free={sum(len(x) for x in fl)}")

crop = reader.img2img(P)
h, w = crop.shape[:2]
print("img", (w, h))

t = time.time()
res = reader.recognize(crop, horizontal_list=hl, free_list=fl, detail=1, batch_size=16)
dt2 = time.time() - t
print(f"recognize: {dt2:.1f}s  boxes={len(res)}")
print("first 3:", [(r[0], r[1]) for r in res[:3]] if res else None)
