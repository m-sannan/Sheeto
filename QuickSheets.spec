# -*- mode: python ; coding: utf-8 -*-
import os
import sys

# credentials.json is secret and not in git; bundle it only if it exists on this machine
CREDENTIALS = [('credentials.json', '.')] if os.path.exists('credentials.json') else []


# File types the Mac app offers to open (Open With, drag onto the icon)
DOCUMENT_TYPES = [
    {
        'CFBundleTypeName': 'Spreadsheet',
        'CFBundleTypeRole': 'Viewer',
        'LSHandlerRank': 'Alternate',
        'LSItemContentTypes': [
            'org.openxmlformats.spreadsheetml.sheet',
            'org.openxmlformats.spreadsheetml.sheet.macroenabled',
            'com.microsoft.excel.xls',
            'org.oasis-open.opendocument.spreadsheet',
            'public.comma-separated-values-text',
            'public.tab-separated-values-text',
        ],
    },
    {
        'CFBundleTypeName': 'Document',
        'CFBundleTypeRole': 'Viewer',
        'LSHandlerRank': 'Alternate',
        'LSItemContentTypes': [
            'org.openxmlformats.wordprocessingml.document',
            'com.microsoft.word.doc',
            'org.oasis-open.opendocument.text',
            'public.rtf',
            'public.html',
            'net.daringfireball.markdown',
            'public.plain-text',
        ],
    },
    {
        'CFBundleTypeName': 'Presentation',
        'CFBundleTypeRole': 'Viewer',
        'LSHandlerRank': 'Alternate',
        'LSItemContentTypes': [
            'org.openxmlformats.presentationml.presentation',
            'com.microsoft.powerpoint.ppt',
            'org.oasis-open.opendocument.presentation',
        ],
    },
]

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
    [],
    exclude_binaries=True,
    name='QuickSheets',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=True,  # pass the opened file to main.py on macOS
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['logo.ico'] if sys.platform == 'win32' else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='QuickSheets',
)
app = BUNDLE(
    coll,
    name='QuickSheets.app',
    icon=None,
    bundle_identifier=None,
    info_plist={'CFBundleDocumentTypes': DOCUMENT_TYPES},
)
