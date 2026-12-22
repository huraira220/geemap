import json, urllib.request

url = "https://api.anaconda.org/package/conda-forge/tesseract"
req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
data = json.load(urllib.request.urlopen(req, timeout=60))
files = [f for f in data.get("files", []) if f.get("attrs", {}).get("subdir") == "win-64"]
files.sort(key=lambda f: f.get("upload_time", ""), reverse=True)
for f in files[:6]:
    print(f.get("basename"), f.get("size"), f.get("upload_time"))
    print("   ", f.get("download_url"))
