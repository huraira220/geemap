import re

MD = r"C:\Users\LENOVO\Documents\Default Project\Pir_e_Kamil_Urdu.md"
text = open(MD, encoding="utf-8").read()
parts = re.split(r"^## صفحہ (\d+)$", text, flags=re.M)
pages = {int(parts[i]): parts[i + 1].strip() for i in range(1, len(parts), 2)}
out = []
for n in (48, 300, 700, 1000):
    out.append(f"===== صفحہ {n} =====")
    out.append(pages[n][:900])
    out.append("")
open(r"C:\Users\LENOVO\Documents\Default Project\ocr_work\spot.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
