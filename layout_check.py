import fitz
p = r"C:\Users\LENOVO\Downloads\GIS Data Hysplit\Pir e Kamil By Umera Ahmed.pdf"
d = fitz.open(p)
for idx in [1, 9, 20]:
    pg = d[idx]
    print(f"=== page {idx+1} rect={pg.rect} ===")
    blocks = pg.get_text("blocks")
    for b in blocks[:12]:
        x0, y0, x1, y1, txt, bno, btype = b
        t = txt.replace("\n", " ")[:40]
        print(f"  x0={x0:6.1f} x1={x1:6.1f} y0={y0:6.1f} y1={y1:6.1f} len={len(txt):4d} {t!r}")
