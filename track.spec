# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['AmberTrail.py'],
    pathex=[],
    binaries=[],
    datas=[('appear.npz','.'),('buff.npz','.'),('claim.png','.'),('dense.npz','.'),('vision.npz','.'),('makehoney.png','.'),('honeytext.png','.'),('emptytext.png','.'),('claimtext.png','.'),('cannontext.png','.'),('bluetext.png','.'),('finder.onnx','.'),('digits.npz','.'),('area.npz','.'),('ekey.png','.'),('natro.dat.json','.'),('ocr.ps1','.'),('tokens.npz','.'),('hp.png','.'),('creatures.npz','.'),('tokenpics.png','.'),('tokenfaces.png','.'),('tokeninfo.json','.'),('buffs.npz','.'),('structure.npz','.'),('confidence.json','.'),('givers.npz','.'),('signs.npz','.'),('field_*.npz','.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'scipy', 'pandas', 'IPython', 'torch'],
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
    name='AmberTrail',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)


