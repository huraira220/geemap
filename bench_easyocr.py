import os, time
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
from PIL import Image
import easyocr

img = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\images\test_p10.png"
im = Image.open(img)
w, h = im.size
right = im.crop((w // 2, 0, w, h))
rp = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\images\bench_right.png"
right.save(rp)
print("half size:", right.size, flush=True)

reader = easyocr.Reader(['ur'], gpu=False, verbose=False)
t = time.time()
res = reader.readtext(rp, detail=0, paragraph=True)
dt = time.time() - t
out = r"C:\Users\LENOVO\Documents\Default Project\ocr_work\easyocr_sample.txt"
with open(out, "w", encoding="utf-8") as f:
    f.write("\n\n".join(res))
print(f"time: {dt:.1f}s  lines: {len(res)}  chars: {sum(len(x) for x in res)}", flush=True)
print("saved", out, flush=True)
