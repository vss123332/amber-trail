# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['AmberTrail.py'],
    pathex=[],
    binaries=[],
    datas=[('appear.npz','.'),('buff.npz','.'),('claim.png','.'),('dense.npz','.'),('vision.npz','.'),('makehoney.png','.'),('honeytext.png','.'),('emptytext.png','.'),('claimtext.png','.'),('cannontext.png','.'),('bluetext.png','.'),('finder.onnx','.'),('digits.npz','.'),('area.npz','.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'scipy', 'pandas', 'IPython', 'torch'],
    noarchive=False,
    optimize=0,
)
drop=lambda t:[q for q in t if 'videoio_ffmpeg' not in q[0] and '_avif' not in q[0]]
b = Analysis(['selfcheck.py'],datas=a.datas and [],excludes=['matplotlib','scipy','pandas','IPython','torch'])
exe = EXE(PYZ(a.pure),a.scripts,[],exclude_binaries=True,name='AmberTrail',console=False,upx=False)
chk = EXE(PYZ(b.pure),b.scripts,[],exclude_binaries=True,name='selfcheck',console=True,upx=False)
COLLECT(exe,chk,drop(a.binaries),drop(a.datas),name='AmberTrail',upx=False)
