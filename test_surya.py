import os, time, traceback
os.environ["OMP_THREAD_LIMIT"] = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

IMG = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\images\bench_right.png"
OUT = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\surya_sample.txt"

t0 = time.time()
try:
    from PIL import Image
    from surya.detection import DetectionPredictor
    from surya.recognition import RecognitionPredictor

    im = Image.open(IMG)
    print("image:", im.size, flush=True)

    t = time.time()
    det = DetectionPredictor()
    rec = RecognitionPredictor()
    print(f"models loaded in {time.time()-t:.1f}s", flush=True)

    t = time.time()
    preds = rec([im], det_predictor=det)
    dt = time.time() - t
    print(f"OCR took {dt:.1f}s", flush=True)

    lines = [ln.text for ln in preds[0].text_lines]
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"lines={len(lines)} chars={sum(len(x) for x in lines)} -> {OUT}", flush=True)
except Exception:
    traceback.print_exc()
print(f"total {time.time()-t0:.1f}s", flush=True)
