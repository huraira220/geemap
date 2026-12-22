import subprocess
import sys

# Install required packages
packages = [
    "torch",
    "torchvision",
    "torchaudio",
    "easyocr",
    "pymupdf",
]

for pkg in packages:
    print(f"Installing {pkg}...")
    result = subprocess.run([sys.executable, "-m", "pip", "install", pkg], capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        print(f"FAILED {pkg}: {result.stderr[:500]}")
    else:
        print(f"OK {pkg}")

print("All done")