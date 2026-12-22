import re

MD = r"C:\Users\LENOVO\Documents\Default Project\Pir_e_Kamil_Urdu.md"
text = open(MD, encoding="utf-8").read()
nums = [int(m) for m in re.findall(r"^## صفحہ (\d+)$", text, re.M)]
print("headings:", len(nums), "first:", nums[0], "last:", nums[-1])
missing = sorted(set(range(1, nums[-1] + 1)) - set(nums))
print("missing pages:", len(missing), missing[:30])
print("duplicates:", len(nums) - len(set(nums)))

# per-page text length sanity
blocks = re.split(r"^## صفحہ (\d+)$", text, flags=re.M)
lens = []
for i in range(1, len(blocks), 2):
    body = blocks[i + 1].split("\n---\n")[0]
    lens.append((int(blocks[i]), len(body.strip())))
short = [b for b in lens if b[1] < 120]
print("pages with <120 chars:", len(short), short[:15])
avg = sum(l for _, l in lens) / len(lens)
print(f"avg chars/page: {avg:.0f}   total chars: {sum(l for _, l in lens)}")
