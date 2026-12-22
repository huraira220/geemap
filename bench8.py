import os, time, sys
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
N = 12
for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[k] = str(N)
import torch
torch.set_num_threads(N)
try:
    torch.set_num_interop_threads(1)
except Exception:
    pass
import cv2
cv2.setNumThreads(1)
import easyocr

P = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\bench_np.png"
for q in (True, False):
    t = time.time()
    reader = easyocr.Reader(["ur"], gpu=False, verbose=False, quantize=q)
    load = time.time() - t
    t = time.time()
    res = reader.readtext(P, detail=0, paragraph=False, width_ths=0.7, canvas_size=1600)
    dt = time.time() - t
    print(f"quantize={q} load={load:.1f}s ocr={dt:.1f}s boxes={len(res)}", flush=True)
    del reader
