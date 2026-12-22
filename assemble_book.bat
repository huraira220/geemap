@echo off
REM Rebuild Pir_e_Kamil_Urdu.md from the OCR cache (safe to run any time).
set OCR_THREADS=10
"C:\Users\LENOVO\anaconda3\python.exe" -u "%~dp0ocr_easyocr_mp.py" --assemble 150
pause
