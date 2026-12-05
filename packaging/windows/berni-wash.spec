# Spec PyInstaller — Berni-Wash Manager (Windows, Lot 11)
# À compiler par le collègue sur son poste Windows. Même point d'entrée
# et mêmes paquets que la version Linux (D4.5).

a = Analysis(
    ['..\\..\\client\\gui\\__main__.py'],
    pathex=['..\\..'],
    binaries=[],
    datas=[
        ('..\\..\\server\\i18n\\*.json', 'server\\i18n'),
    ],
    hiddenimports=[
        'client.local',
        'client.protocole',
        'server.services.finance',
        'PySide6.QtCore',
        'PySide6.QtWidgets',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='berni-wash-manager',
    debug=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='berni-wash-manager-windows',
)
