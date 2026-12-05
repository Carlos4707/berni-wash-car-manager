# Spec PyInstaller — Berni-Wash Manager (Linux, Lot 11)
# Point d'entrée identique sur Windows : client/gui/__main__.py
# Les paquets client/ ET server/ sont embarqués : client/local/operations.py
# importe server.services.finance.empreinte_payload.

a = Analysis(
    ['../../client/gui/__main__.py'],
    pathex=['../..'],
    binaries=[],
    datas=[
        ('../../server/i18n/*.json', 'server/i18n'),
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
    name='berni-wash-manager-linux',
)
