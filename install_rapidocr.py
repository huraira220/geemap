import subprocess
import sys

print("Installing rapidocr-onnxruntime...")
result = subprocess.run([sys.executable, "-m", "pip", "install", "rapidocr-onnxruntime"], capture_output=True, text=True, timeout=300)
print(result.stdout[-1000:])
if result.returncode != 0:
    print("FAILED:", result.stderr[-1000:])
else:
    print("OK rapidocr")
