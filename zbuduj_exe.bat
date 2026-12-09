@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Buduje program KSeF-przelewy.exe - to potrwa okolo 2 minut...
python -m pip install --upgrade pyinstaller "PySide6-Essentials>=6.7" || goto blad
python test_ksef.py || goto blad
python test_okno.py || goto blad
python -m PyInstaller --noconfirm --clean --onefile --windowed --icon ikona.ico --add-data "ikona.ico;." --name "KSeF-przelewy" ksef_przelewy_okno.py || goto blad
echo.
echo GOTOWE: plik dist\KSeF-przelewy.exe - ten plik wysylasz klientowi.
explorer dist
pause
exit /b 0
:blad
echo.
echo Cos poszlo nie tak - skopiuj komunikat powyzej i wyslij go.
pause
exit /b 1
