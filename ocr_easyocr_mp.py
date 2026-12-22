"""
Parallel, resumable Urdu OCR of a two-page-spread PDF using EasyOCR.

Layout facts (verified on this file):
  * PDF has 559 pages. Page 1 is a portrait cover; pages 2..559 are A3-landscape
    spreads holding two A4 book pages each.
  * On a spread the RIGHT half is the earlier book page (Urdu reads RTL).

Pipeline:
  render pages once (sequential, cached PNG)
    -> split spread into halves -> EasyOCR (ur) in parallel workers
    -> one .txt per half (resumable cache)
    -> assemble one Markdown file

Usage:
  python ocr_easyocr_mp.py [start] [end] [workers] [dpi]
  python ocr_easyocr_mp.py --assemble [dpi]
"""
import os

_THREADS = os.environ.get("OCR_THREADS", "1")
os.environ["OMP_THREAD_LIMIT"] = _THREADS
os.environ["OMP_NUM_THREADS"] = _THREADS
os.environ["MKL_NUM_THREADS"] = _THREADS
os.environ["OPENBLAS_NUM_THREADS"] = _THREADS
os.environ["NUMEXPR_NUM_THREADS"] = _THREADS
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import re
import sys
import time
import traceback

WORK_DIR = r"C:\Users\LENOVO\Documents\Default Project\ocr_work"
IMG_DIR = os.path.join(WORK_DIR, "spread")
HALF_DIR = os.path.join(WORK_DIR, "halves")
MD_PATH = r"C:\Users\LENOVO\Documents\Default Project\Pir_e_Kamil_Urdu.md"
PDF_PATH = r"C:\Users\LENOVO\Documents\Default Project\pir_e_kamil_source.pdf"

os.makedirs(IMG_DIR, exist_ok=True)
os.makedirs(HALF_DIR, exist_ok=True)

WATERMARK = re.compile(r"pdfbooksfree|www\.", re.IGNORECASE)
URDU = re.compile(r"[\u0600-\u06FF]")

_reader = None


# --------------------------------------------------------------------------- #
# worker side
# --------------------------------------------------------------------------- #
def _worker_init():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    # keep torch / easyocr chatter out of the job log
    try:
        sys.stderr = open(os.devnull, "w")
    except Exception:
        pass
    import warnings
    warnings.filterwarnings("ignore")


def get_reader():
    global _reader
    if _reader is None:
        import torch
        n = int(os.environ.get("OCR_THREADS", "1"))
        torch.set_num_threads(n)
        try:
            torch.set_num_interop_threads(1)
        except Exception:
            pass
        try:
            import cv2
            cv2.setNumThreads(1)
        except Exception:
            pass
        import easyocr
        _reader = easyocr.Reader(["ur"], gpu=False, verbose=False)
    return _reader


def _read(reader, path, **over):
    kw = {"detail": 0, "paragraph": False, "width_ths": 0.7,
          "canvas_size": 1600, "mag_ratio": 1.0}
    kw.update(over)
    return reader.readtext(path, **kw)


def safe_readtext(reader, img_path):
    """EasyOCR sometimes dies (quantized-LSTM RuntimeError) on particular page
    content. Retry with progressively safer settings, then OCR the page in
    horizontal strips as a last resort."""
    attempts = [
        {},
        {"paragraph": False},
        {"paragraph": False, "batch_size": 1, "mag_ratio": 1.0, "min_size": 5},
        {"paragraph": False, "decoder": "beamsearch",
         "contrast_ths": 0.05, "adjust_contrast": 0.7},
    ]
    last = None
    for over in attempts:
        try:
            return _read(reader, img_path, **over)
        except Exception as e:  # noqa: BLE001
            last = e

    from PIL import Image
    im = Image.open(img_path)
    w, h = im.size
    out = []
    for k in range(4):
        y0, y1 = h * k // 4, h * (k + 1) // 4
        sp = f"{img_path[:-4]}_strip{k}.png"
        try:
            im.crop((0, y0, w, y1)).save(sp)
            out.extend(_read(reader, sp))
        except Exception:  # noqa: BLE001
            pass
        finally:
            try:
                os.remove(sp)
            except OSError:
                pass
    if out:
        return out
    raise last


def clean(text):
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s or WATERMARK.search(s):
            continue
        if re.fullmatch(r"[\d\s.,\-–—]+", s):
            continue
        s = re.sub(r"\s{2,}", " ", s.replace("_", " ")).strip()
        if len(s) <= 2 and not URDU.search(s):
            continue
        out.append(s)
    return "\n".join(out)


def half_path(i, side):
    return os.path.join(HALF_DIR, f"p{i:04d}_{side}.txt")


def job(spec):
    """spec = (pdf_page, side) ; side 'r' | 'l' for spreads, 'c' for single pages."""
    i, side, dpi = spec
    out = half_path(i, side)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return i, side, 0, "cached"
    try:
        from PIL import Image
        img = os.path.join(IMG_DIR, f"p{i:04d}_{dpi}.png")
        im = Image.open(img)
        w, h = im.size
        if side == "c":
            box = (0, 0, w, h)
        elif side == "r":
            box = (w // 2, 0, w, h)
        else:
            box = (0, 0, w // 2, h)
        crop_path = os.path.join(IMG_DIR, f"crop_{i:04d}_{side}.png")
        im.crop(box).save(crop_path)
        try:
            res = safe_readtext(get_reader(), crop_path)
        finally:
            try:
                os.remove(crop_path)
            except OSError:
                pass
        text = clean("\n".join(res))
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        return i, side, len(text), "ok"
    except Exception as e:  # noqa: BLE001
        msg = traceback.format_exc().strip().splitlines()[-1]
        return i, side, 0, f"ERR {type(e).__name__}: {msg}"


# --------------------------------------------------------------------------- #
# main side
# --------------------------------------------------------------------------- #
def page_layout():
    """pdf page -> True if it is a single (portrait) page rather than a spread."""
    import pymupdf
    doc = pymupdf.open(PDF_PATH)
    flags = {i: doc[i - 1].rect.height > doc[i - 1].rect.width
             for i in range(1, len(doc) + 1)}
    doc.close()
    return flags


def render_pages(pages, dpi):
    """Render pages sequentially so two workers never write the same PNG."""
    import pymupdf
    todo = [p for p in pages
            if not os.path.exists(os.path.join(IMG_DIR, f"p{p:04d}_{dpi}.png"))]
    if not todo:
        return
    print(f"rendering {len(todo)} page(s) at {dpi} DPI ...", flush=True)
    doc = pymupdf.open(PDF_PATH)
    t0 = time.time()
    for n, p in enumerate(todo, 1):
        pix = doc[p - 1].get_pixmap(
            matrix=pymupdf.Matrix(dpi / 72, dpi / 72), colorspace=pymupdf.csGRAY)
        pix.save(os.path.join(IMG_DIR, f"p{p:04d}_{dpi}.png"))
        if n % 25 == 0 or n == len(todo):
            print(f"  rendered {n}/{len(todo)} ({time.time()-t0:.0f}s)", flush=True)
    doc.close()


URDU_CH = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")

# Arabic-block letters that EasyOCR emits but Urdu text never uses; map them to
# the Urdu forms so the book is orthographically consistent.  Also fold
# Arabic-Indic digits onto the Urdu ones and drop the tatweel.
_TRANS = str.maketrans({
    "\u0643": "\u06A9",   # ك -> ک
    "\u064A": "\u06CC",   # ي -> ی
    "\u0647": "\u06C1",   # ه -> ہ
    "\u06C0": "\u06C1",   # ۀ -> ہ
    "\u0640": "",          # tatweel
    **{chr(0x0660 + i): chr(0x06F0 + i) for i in range(10)},
})


def normalize_urdu(s):
    s = s.translate(_TRANS)
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\s+([،۔؛؟:!])", r"\1", s)
    return s.strip(" -_|")


def scrub(body):
    """Drop OCR junk lines: keep lines that are mostly Urdu script."""
    out = []
    for ln in body.splitlines():
        s = normalize_urdu(ln)
        if not s or WATERMARK.search(s):
            continue
        n_ur = len(URDU_CH.findall(s))
        n_vis = sum(1 for ch in s if not ch.isspace())
        if n_vis == 0:
            continue
        if n_ur == 0:
            continue
        if n_ur / n_vis < 0.75 and n_ur < 25:
            continue
        if len(s) < 7:
            continue
        out.append(s)
    return out


def assemble(dpi):
    print("reading cached pages ...", flush=True)
    flags = page_layout()
    parts = [
        "# پیرِ کامل\n\n",
        "*از: عمیرہ احمد*\n\n",
        f"> اردو متن برآمدہ از `{os.path.basename(PDF_PATH)}` "
        f"({len(flags)} صفحات، ہر اسپریڈ پر دو کتابی صفحات) — "
        f"{dpi} DPI رینڈر، EasyOCR (اردو)۔\n\n",
        "> یہ مشینی OCR ہے؛ نستعلیق متن میں کہیں کہیں غلط الفاظ، "
        "اعراب یا انگریزی اصطلاحات ممکن ہیں۔\n",
    ]
    missing = 0
    for i in sorted(flags):
        if flags[i]:
            p = half_path(i, "c")
            body = ""
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    body = f.read().strip()
            if not body:
                missing += 1
            parts.append("\n---\n\n## سرورق\n\n")
            rows = scrub(body)
            if len(rows) >= 2:
                parts.append("  \n".join(rows))
                parts.append("\n")
            elif not body:
                pass
            continue
        for side in ("r", "l"):
            p = half_path(i, side)
            body = ""
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    body = f.read().strip()
            rows = scrub(body)
            if not rows:
                missing += 1
            book_no = (2 * i - 3) if side == "r" else (2 * i - 2)
            parts.append(f"\n---\n\n## صفحہ {book_no}\n\n")
            if rows:
                parts.append("  \n".join(rows))
                parts.append("\n")

    text = "".join(parts)
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write(text)
    size = os.path.getsize(MD_PATH)
    print(f"WROTE {MD_PATH}  {size} bytes ({size/1048576:.2f} MB)  "
          f"empty_pages={missing}", flush=True)
    return missing


def main():
    args = sys.argv[1:]
    if args and args[0] == "--assemble":
        dpi = int(args[1]) if len(args) > 1 else 300
        assemble(dpi)
        return

    start = int(args[0]) if len(args) > 0 else 1
    end = int(args[1]) if len(args) > 1 else 559
    workers = int(args[2]) if len(args) > 2 else 8
    dpi = int(args[3]) if len(args) > 3 else 300

    flags = page_layout()
    pages = [i for i in range(start, end + 1) if i in flags]

    render_pages(pages, dpi)

    specs = []
    for i in pages:
        if flags[i]:
            specs.append((i, "c", dpi))
        else:
            specs.append((i, "r", dpi))
            specs.append((i, "l", dpi))

    todo = [s for s in specs
            if not (os.path.exists(half_path(s[0], s[1]))
                    and os.path.getsize(half_path(s[0], s[1])) > 0)]
    total = len(todo)
    print(f"{total} page-half(s) to OCR (workers={workers}, dpi={dpi})", flush=True)
    if not total:
        return

    from concurrent.futures import ProcessPoolExecutor, as_completed
    t0 = time.time()
    done = errs = 0
    failed = []
    with ProcessPoolExecutor(max_workers=workers, initializer=_worker_init) as ex:
        futs = {ex.submit(job, s): s for s in todo}
        for fut in as_completed(futs):
            i, side, chars, status = fut.result()
            done += 1
            if status.startswith("ERR"):
                errs += 1
                failed.append(f"{i}{side}")
                print(f"[{done}/{total}] PDF {i}{side} {status}", flush=True)
            if done % 20 == 0 or done == total:
                el = time.time() - t0
                rate = done / el if el else 0
                eta = (total - done) / rate / 60 if rate else 0
                print(f"[{done}/{total}] {rate*60:.1f} halves/min | "
                      f"elapsed {el/60:.1f} min | ETA {eta:.1f} min | errs {errs}",
                      flush=True)
    print(f"DONE {done-errs}/{total} halves in {(time.time()-t0)/60:.1f} min, "
          f"errors={errs}", flush=True)
    if failed:
        print("FAILED:", " ".join(failed[:40]), flush=True)


if __name__ == "__main__":
    main()
