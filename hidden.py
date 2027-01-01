"""Runs a program on a Windows desktop of its own, which nobody sees and which cannot take the focus: py hidden.py uishots.py"""
import ctypes as c,subprocess,sys
from ctypes import wintypes as w
class Start(c.Structure):_fields_=[('cb',w.DWORD),('r',w.LPWSTR),('desk',w.LPWSTR),('title',w.LPWSTR)]+[(f'n{i}',w.DWORD) for i in range(8)]+[('show',w.WORD),('r2',w.WORD),('p',c.c_void_p),('i',w.HANDLE),('o',w.HANDLE),('e',w.HANDLE)]
class Info(c.Structure):_fields_=[('p',w.HANDLE),('t',w.HANDLE),('pid',w.DWORD),('tid',w.DWORD)]
u,k=c.WinDLL('user32',use_last_error=True),c.WinDLL('kernel32',use_last_error=True);u.CreateDesktopW.restype=w.HANDLE;u.CreateDesktopW.argtypes=[w.LPCWSTR,c.c_void_p,c.c_void_p,w.DWORD,w.DWORD,c.c_void_p];k.GetStdHandle.restype=w.HANDLE
k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];k.GetExitCodeProcess.argtypes=[w.HANDLE,c.c_void_p];k.TerminateProcess.argtypes=[w.HANDLE,w.UINT];k.SetHandleInformation.argtypes=[w.HANDLE,w.DWORD,w.DWORD];u.CloseDesktop.argtypes=[w.HANDLE]
d=u.CreateDesktopW('amber_test',None,None,0,0x10000000,None);assert d,c.get_last_error()
s=Start();s.cb=c.sizeof(s);s.desk='amber_test';s.n7=0x100;s.i,s.o,s.e=[k.GetStdHandle(w.DWORD(v&0xffffffff)) for v in (-10,-11,-12)]
for h in (s.o,s.e):k.SetHandleInformation(h,1,1)
q=Info();line=c.create_unicode_buffer(subprocess.list2cmdline([sys.executable,*sys.argv[1:]]))
if not k.CreateProcessW(None,line,None,None,True,0x4000,None,None,c.byref(s),c.byref(q)):raise SystemExit(f'not started: {c.get_last_error()}')          # 0x4000: below normal priority
if k.WaitForSingleObject(q.p,110000):k.TerminateProcess(q.p,1);print('took too long, ended')
code=w.DWORD();k.GetExitCodeProcess(q.p,c.byref(code));u.CloseDesktop(d);sys.exit(code.value&0xff)
