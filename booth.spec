# PyInstaller: genera dist\BoothEventos\BoothEventos.exe
# -*- mode: python ; coding: utf-8 -*-
a = Analysis(
    ['booth_eventos.py'],
    pathex=[],
    datas=[('plantillas', 'plantillas'), ('fuentes', 'fuentes')],
    hiddenimports=['win32print', 'win32ui', 'win32con', 'qrcode', 'PIL.ImageWin', 'preparar', 'diseno', 'eventos', 'ui_comun', 'PySide6.QtNetwork'],
    excludes=['tkinter', 'PySide6.QtWebEngineCore', 'PySide6.Qt3DCore', 'PySide6.QtQuick', 'PySide6.QtQml'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='BoothEventos',
          console=False, icon='assets/booth.ico')
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='BoothEventos')
