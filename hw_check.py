import os
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
import subprocess

try:
    import torch
    print("torch:", torch.__version__)
    print("cuda available:", torch.cuda.is_available())
    print("cuda devices:", torch.cuda.device_count())
    if torch.cuda.is_available():
        print("device:", torch.cuda.get_device_name(0))
    print("threads:", torch.get_num_threads())
except Exception as e:
    print("torch err:", e)

for cmd in [["wmic","path","win32_VideoController","get","name,AdapterRAM"],
            ["wmic","logicaldisk","get","caption,size,freespace"]]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        print(r.stdout)
    except Exception as e:
        print("err", e)
