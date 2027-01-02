@echo off
rem Version 0.9.61 (steht auch in pricecheck\version.py, version.txt, den Anleitungen und news.json)
cd /d "%~dp0"
if not exist build\venv py -m venv build\venv
build\venv\Scripts\python -m pip install -q pyinstaller || exit /b 1
build\venv\Scripts\python -m PyInstaller --noconfirm --onefile --windowed --noupx --name PoE2PriceChecker ^
  --version-file ..\version.txt --icon ..\pricecheck\icon.ico --add-data "..\pricecheck\icon.ico;pricecheck" --add-data "..\pricecheck\ocr.ps1;pricecheck" --add-data "..\pricecheck\seed;pricecheck\seed" --add-data "..\tools\mods.json;pricecheck\seed" --add-data "..\tools\names.json;pricecheck\seed" ^
  --distpath dist\neu --workpath build\work --specpath build main.pyw
