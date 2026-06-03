# PyInstaller spec — NFT Art Generator (Windows)
# Run: python -m PyInstaller NFTArtGenerator.spec --noconfirm
# Output: dist/NFT Art Generator.exe  (single portable file)

import sys
from pathlib import Path

block_cipher = None

# Bundle Python runtime DLLs explicitly (fixes Store Python / LoadLibrary errors)
def _python_runtime_binaries():
    candidates = []
    roots = [
        Path(sys.base_prefix),
        Path(sys.executable).resolve().parent,
    ]
    dll_names = [
        "python313.dll",
        "python3.dll",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
        "msvcp140.dll",
    ]
    seen = set()
    for root in roots:
        for name in dll_names:
            path = root / name
            key = path.name.lower()
            if path.is_file() and key not in seen:
                seen.add(key)
                candidates.append((str(path), "."))
    return candidates


a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=_python_runtime_binaries(),
    datas=[],
    hiddenimports=[
        "PIL",
        "PIL.Image",
        "PIL._imaging",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Trim unused Qt modules (smaller build, fewer missing optional DLLs)
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtQuick",
        "PySide6.QtQml",
        "PySide6.Qt3D",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtMultimedia",
        "PySide6.QtLocation",
        "PySide6.QtBluetooth",
        "PySide6.QtNfc",
        "PySide6.QtSensors",
        "PySide6.QtSerialPort",
        "PySide6.QtTest",
        "matplotlib",
        "tkinter",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="NFT Art Generator",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
