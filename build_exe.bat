@echo off
cd /d "%~dp0"
echo Installing dependencies...
python -m pip install -r requirements.txt pyinstaller -q
echo.
echo Building NFT Art Generator.exe (one-file)...
python -m PyInstaller NFTArtGenerator.spec --noconfirm --clean
echo.
if exist "dist\NFT Art Generator.exe" (
    echo.
    echo ============================================
    echo   BASARILI - Bu dosyayi calistirin:
    echo   %~dp0dist\NFT Art Generator.exe
    echo ============================================
    echo.
    echo NOT: build\ klasorundeki exe CALISMAZ.
    echo      Sadece dist\ icindeki exe kullanin.
    start "" "%~dp0dist"
) else (
    echo Build failed. Check errors above.
)
pause
