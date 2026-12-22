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
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_out2.txt"
im = Image.open(IMG)
w, h = im.size
crop = im.crop((w // 2, 0, w, h))
reader = easyocr.Reader(["ur"], gpu=False, verbose=False)
log = []

for scale in (1 / 3.0, 0.25):
    c = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS)
    p = rf"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_s{scale:.2f}.png"
    c.save(p)
    t = time.time()
    res = reader.readtext(p, detail=0, paragraph=True, width_ths=0.6, batch_size=16)
    dt = time.time() - t
    txt = "\n".join(res)
    log.append(f"### scale={scale:.3f} size={c.size} time={dt:.1f}s lines={len(res)} chars={len(txt)}")
    log.append(txt)
    log.append("")
    print(f"scale={scale:.3f}: {dt:.1f}s chars={len(txt)}", flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(log))
print("wrote", OUT)
