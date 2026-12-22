import os, time, sys
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8
os.environ["OMP_NUM_THREADS"] = str(N)
os.environ["MKL_NUM_THREADS"] = str(N)
os.environ["OPENBLAS_NUM_THREADS"] = str(N)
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
reader = easyocr.Reader(["ur"], gpu=False, verbose=False)
t = time.time()
res = reader.readtext(P, detail=0, paragraph=False, width_ths=0.7, canvas_size=1600)
dt = time.time() - t
print(f"threads={N}  {dt:.1f}s  boxes={len(res)} chars={sum(len(x) for x in res)}", flush=True)
