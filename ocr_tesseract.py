"""
OCR a two-page-spread Urdu PDF into Markdown using Tesseract (urd model).

Each PDF page is an A3 landscape spread containing two book pages:
  right half = earlier page, left half = later page (Urdu reads right-to-left).

Pipeline:
  render page @300dpi grayscale -> split halves -> OCR each half -> resumable .txt
  -> assemble single Markdown file.

Usage: python ocr_tesseract.py [start_pdf_page] [end_pdf_page] [workers]
"""
import os
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

import re
import sys
import time
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
from concurrent.futures import ProcessPoolExecutor, as_completed

PDF_PATH = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
WORK_DIR = r"C:\Users\LENOVO\Documents\Default Project\ocr_work"
PAGE_DIR = os.path.join(WORK_DIR, "pages")
IMG_DIR = os.path.join(WORK_DIR, "images")
MD_PATH = r"C:\Users\LENOVO\Documents\Default Project\Pir_e_Kamil_OCR.md"

TESSERACT_EXE = r"C:\Users\LENOVO\anaconda3\tesseract\tesseract.exe"
TESSDATA_DIR = r"C:\Users\LENOVO\Documents\Default Project\tessdata"

os.makedirs(PAGE_DIR, exist_ok=True)
os.makedirs(IMG_DIR, exist_ok=True)
pytesseract.pytesseract.tesseract_cmd = TESSERACT_EXE
os.environ["TESSDATA_PREFIX"] = TESSDATA_DIR
os.environ["OMP_THREAD_LIMIT"] = "1"

DPI = 300
WATERMARK = re.compile(r"pdfbooksfree", re.IGNORECASE)


def paths(i):
    return (os.path.join(IMG_DIR, f"page_{i:04d}.png"),
            os.path.join(PAGE_DIR, f"page_{i:04d}.json"))


def clean_text(raw):
    out = []
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            out.append("")
            continue
        if WATERMARK.search(s):
            continue
        if re.fullmatch(r"[\d\-\s.]+", s):      # standalone page numbers
            continue
        out.append(s)
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def ocr_image(img_path):
    raw = pytesseract.image_to_string(img_path, lang="urd", config="--psm 3")
    return clean_text(raw)


def render_page(i):
    img, _ = paths(i)
    if os.path.exists(img) and os.path.getsize(img) > 0:
        return img
    doc = fitz.open(PDF_PATH)
    page = doc[i - 1]
    pix = page.get_pixmap(matrix=fitz.Matrix(DPI / 72, DPI / 72), colorspace=fitz.csGRAY)
    pix.save(img)
    doc.close()
    return img


def ocr_one(i):
    """Returns (i, ok, info). Writes JSON-ish text file: right \n<sep>\n left."""
    img, out_path = paths(i)
    if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
        return i, True, "cached"
    try:
        render_page(i)
        im = Image.open(img)
        w, h = im.size
        right = im.crop((w // 2, 0, w, h))
        left = im.crop((0, 0, w // 2, h))
        tmp_r = img.replace(".png", "_r.png")
        tmp_l = img.replace(".png", "_l.png")
        right.save(tmp_r)
        left.save(tmp_l)
        text_r = ocr_image(tmp_r)
        text_l = ocr_image(tmp_l)
        os.remove(tmp_r)
        os.remove(tmp_l)
        # right page comes first in Urdu reading order
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text_r + "\n\n\f\n\n" + text_l)
        return i, True, len(text_r) + len(text_l)
    except Exception as e:
        return i, False, f"{type(e).__name__}: {e}"


def main():
    if not os.path.exists(TESSERACT_EXE):
        print("ERROR: tesseract not found at", TESSERACT_EXE, flush=True)
        sys.exit(1)
    print("tesseract:", pytesseract.get_tesseract_version(), flush=True)
    print("langs:", pytesseract.get_languages(config=""), flush=True)

    doc = fitz.open(PDF_PATH)
    total = len(doc)
    doc.close()
    print(f"Total PDF pages: {total}", flush=True)

    start = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    end = int(sys.argv[2]) if len(sys.argv) > 2 else total
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 8

    todo = [i for i in range(start, end + 1)
            if not (os.path.exists(paths(i)[1]) and os.path.getsize(paths(i)[1]) > 0)]
    print(f"Pages to OCR: {len(todo)} (workers={workers})", flush=True)

    t0 = time.time()
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(ocr_one, i): i for i in todo}
        for fut in as_completed(futs):
            i, ok, info = fut.result()
            done += 1
            if not ok:
                print(f"  page {i} ERROR: {info}", flush=True)
            if done % 10 == 0 or done == len(todo):
                el = time.time() - t0
                rate = done / el if el else 0
                eta = (len(todo) - done) / rate / 60 if rate else 0
                print(f"  {done}/{len(todo)} | {rate:.2f} pages/s | ETA {eta:.1f} min", flush=True)

    # Assemble
    parts = ["# پیر کامل\n", "\n*Author: Umera Ahmed*\n",
             f"\n*OCR-converted from PDF ({total} PDF pages / {total*2} book pages)*\n"]
    for i in range(1, total + 1):
        _, p = paths(i)
        body = ""
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                body = f.read().strip()
        right_no = 2 * i - 3
        left_no = 2 * i - 2
        parts.append(f"\n\n---\n\n## صفحہ {right_no} (PDF {i})\n\n")
        if body:
            parts.append(body)
            parts.append("\n")
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("".join(parts))
    print("WROTE:", MD_PATH, os.path.getsize(MD_PATH), "bytes", flush=True)


if __name__ == "__main__":
    main()
