import os
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
os.environ['PYTHONIOENCODING'] = 'utf-8'

import fitz
import easyocr
import gc
import sys

# Force UTF-8 stdout
sys.stdout.reconfigure(encoding='utf-8')

PDF_PATH = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
MD_PATH = r"C:\Users\LENOVO\Documents\Default Project\Pir_e_Kamil_OCR.md"
TEMP_DIR = r"C:\Users\LENOVO\Documents\Default Project\ocr_temp"

os.makedirs(TEMP_DIR, exist_ok=True)

print("Initializing EasyOCR reader (Urdu + English)...")
# verbose=False to avoid progress bar Unicode issues
reader = easyocr.Reader(['ur', 'en'], gpu=False, verbose=False)

doc = fitz.open(PDF_PATH)
total_pages = len(doc)
print(f"Total pages: {total_pages}")

DPI = 300
MATRIX = fitz.Matrix(DPI / 72.0, DPI / 72.0)

output_lines = []
output_lines.append("# پیر کامل\n\n")
output_lines.append(f"*OCR converted from PDF ({total_pages} pages)*\n\n")

for page_num in range(total_pages):
    if page_num % 10 == 0:
        print(f"Processing page {page_num + 1}/{total_pages}...")
    
    page = doc[page_num]
    
    # Render page to image
    pix = page.get_pixmap(matrix=MATRIX, alpha=False)
    img_path = os.path.join(TEMP_DIR, f"page_{page_num + 1}.png")
    pix.save(img_path)
    
    # OCR the image
    try:
        results = reader.readtext(img_path, detail=0, paragraph=True)
        page_text = "\n\n".join(results) if results else ""
    except Exception as e:
        page_text = f"[OCR Error on page {page_num + 1}: {e}]"
    
    # Add to output
    output_lines.append(f"\n\n---\n\n## Page {page_num + 1}\n\n")
    output_lines.append(page_text)
    output_lines.append("\n")
    
    # Clean up temp image
    try:
        os.remove(img_path)
    except:
        pass
    
    # Save progress every 25 pages
    if (page_num + 1) % 25 == 0:
        with open(MD_PATH, 'w', encoding='utf-8') as f:
            f.write("".join(output_lines))
        print(f"  -> Saved progress at page {page_num + 1}")
        gc.collect()

# Final save
with open(MD_PATH, 'w', encoding='utf-8') as f:
    f.write("".join(output_lines))

print(f"\nDone! Saved to {MD_PATH}")

# Cleanup temp dir
try:
    os.rmdir(TEMP_DIR)
except:
    pass