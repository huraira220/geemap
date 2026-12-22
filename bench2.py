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
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_out.txt"
im = Image.open(IMG)
w, h = im.size
crop = im.crop((w // 2, 0, w, h))

reader = easyocr.Reader(["ur"], gpu=False, verbose=False)
log = []


def run(tag, scale, **kw):
    c = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS)
    p = rf"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_{tag}.png"
    c.save(p)
    t = time.time()
    res = reader.readtext(p, detail=0, **kw)
    dt = time.time() - t
    txt = "\n".join(res)
    log.append(f"### {tag} scale={scale} size={c.size} time={dt:.1f}s lines={len(res)} chars={len(txt)} kw={kw}")
    log.append(txt)
    log.append("")
    print(f"{tag}: {dt:.1f}s size={c.size} lines={len(res)} chars={len(txt)}", flush=True)


run("a150_b16", 0.5, paragraph=True, width_ths=0.6, batch_size=16)
run("a300_b16", 1.0, paragraph=True, width_ths=0.6, batch_size=16)

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(log))
print("wrote", OUT)
