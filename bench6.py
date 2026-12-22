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

IMG = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\spread\p0200_150.png"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_np.txt"
im = Image.open(IMG)
w, h = im.size
crop = im.crop((w // 2, 0, w, h))
p = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_np.png"
crop.save(p)
print("crop", crop.size)

reader = easyocr.Reader(["ur"], gpu=False, verbose=False)
for tag, kw in (("no_para", {"paragraph": False, "width_ths": 0.7, "canvas_size": 1600}),
                ("no_para_small", {"paragraph": False, "width_ths": 0.7,
                                   "canvas_size": 1200, "mag_ratio": 0.8})):
    t = time.time()
    res = reader.readtext(p, detail=0, **kw)
    dt = time.time() - t
    txt = "\n".join(res)
    print(f"{tag}: {dt:.1f}s boxes={len(res)} chars={len(txt)}", flush=True)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(f"### {tag} {dt:.1f}s boxes={len(res)} chars={len(txt)}\n{txt}\n\n")
print("done")
