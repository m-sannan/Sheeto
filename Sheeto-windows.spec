# -*- mode: python ; coding: utf-8 -*-
import os
import sys

# credentials.json is secret and not in git; bundle it only if it exists on this machine
CREDENTIALS = [('credentials.json', '.')] if os.path.exists('credentials.json') else []


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=CREDENTIALS,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Sheeto',
    console=False,
    upx=False,
    icon='logo.ico',
)
