"""Windows per-user launch shortcuts: App Paths and Shell Link. No shell or admin."""
import ctypes
import os
import uuid
from pathlib import Path

KEY = r'Software\Microsoft\Windows\CurrentVersion\App Paths\LINA.exe'
OWNER = 'LINAReaderShortcut'
MARKER = 'LINA Reader application'
OLD_MARKER = 'LINA Reader data folder'

def norm(path):
    return os.path.normcase(os.path.abspath(os.fspath(path)))

def register(target, library_root, registry):
    """Register the real installed EXE, upgrading only our old data-folder alias."""
    target = str(Path(target).absolute())
    old_target = norm(Path(library_root)/'.launcher'/'LINA.exe')
    def values(hive, access=0):
        try:
            with registry.OpenKey(hive, KEY, 0, registry.KEY_READ | access) as k:
                def read(name):
                    try:return registry.QueryValueEx(k, name)[0]
                    except FileNotFoundError:return None
                return (read(''), read(OWNER))
        except FileNotFoundError:return None

    current = values(registry.HKEY_CURRENT_USER)
    owned = current is not None and isinstance(current[0],str) and (
        (current[1]==MARKER and norm(current[0])==norm(target)) or
        (current[1]==OLD_MARKER and norm(current[0])==old_target))
    if current is not None and not owned:
        return False
    if current is None:
        for view in {0, getattr(registry,'KEY_WOW64_64KEY',0), getattr(registry,'KEY_WOW64_32KEY',0)}:
            try:
                if values(registry.HKEY_LOCAL_MACHINE, view) is not None:return False
            except OSError as e:
                if getattr(e,'winerror',None)!=87:raise
    if current==(target,MARKER):return True
    with registry.CreateKeyEx(registry.HKEY_CURRENT_USER,KEY,0,registry.KEY_SET_VALUE) as k:
        registry.SetValueEx(k,'',0,registry.REG_SZ,target)
        registry.SetValueEx(k,OWNER,0,registry.REG_SZ,MARKER)
    return True

class GUID(ctypes.Structure):
    _fields_=[('Data1',ctypes.c_uint32),('Data2',ctypes.c_uint16),('Data3',ctypes.c_uint16),('Data4',ctypes.c_ubyte*8)]

def guid(value):
    return GUID.from_buffer_copy(uuid.UUID(value).bytes_le)

def checked(hr, action):
    if hr < 0:raise OSError(f'{action} failed (0x{hr & 0xffffffff:08X}).')

def desktop_path():
    """Find the current user's real desktop, including a redirected desktop."""
    shell=ctypes.WinDLL('shell32',use_last_error=True)
    ole=ctypes.WinDLL('ole32',use_last_error=True)
    get=shell.SHGetKnownFolderPath
    get.argtypes=[ctypes.POINTER(GUID),ctypes.c_uint32,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)]
    get.restype=ctypes.c_int32
    free=ole.CoTaskMemFree;free.argtypes=[ctypes.c_void_p];free.restype=None
    result=ctypes.c_void_p()
    folder=guid('B4BFCC3A-DB2C-424C-B029-7FE99A87C641')
    try:
        checked(get(ctypes.byref(folder),0,None,ctypes.byref(result)),'Find Desktop')
        if not result.value:raise OSError('Desktop path unavailable.')
        return Path(ctypes.wstring_at(result.value))
    finally:
        if result.value:free(result)

def create_shell_link(link, target):
    """Use the native IShellLinkW/IPersistFile COM interfaces; no dependency or console."""
    ole=ctypes.WinDLL('ole32',use_last_error=True)
    ole.CoInitializeEx.argtypes=[ctypes.c_void_p,ctypes.c_uint32];ole.CoInitializeEx.restype=ctypes.c_int32
    ole.CoUninitialize.argtypes=[];ole.CoUninitialize.restype=None
    ole.CoCreateInstance.argtypes=[ctypes.POINTER(GUID),ctypes.c_void_p,ctypes.c_uint32,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p)]
    ole.CoCreateInstance.restype=ctypes.c_int32
    HRESULT=ctypes.c_int32; PTR=ctypes.c_void_p; WSTR=ctypes.c_wchar_p
    def method(obj,index,restype,*argtypes):
        table=ctypes.cast(obj,ctypes.POINTER(ctypes.POINTER(PTR))).contents
        fn=ctypes.WINFUNCTYPE(restype,PTR,*argtypes)(table[index])
        return lambda *args:fn(obj,*args)
    initialized=ole.CoInitializeEx(None,2)
    if initialized<0 and (initialized & 0xffffffff)!=0x80010106:checked(initialized,'Initialize Shell Link')
    shell=PTR();persist=PTR()
    try:
        clsid=guid('00021401-0000-0000-C000-000000000046')
        iid=guid('000214F9-0000-0000-C000-000000000046')
        checked(ole.CoCreateInstance(ctypes.byref(clsid),None,1,ctypes.byref(iid),ctypes.byref(shell)),'Create Shell Link')
        checked(method(shell,20,HRESULT,WSTR)(str(target)),'Set shortcut target')
        checked(method(shell,9,HRESULT,WSTR)(str(Path(target).parent)),'Set shortcut folder')
        checked(method(shell,7,HRESULT,WSTR)('LINA Reader'),'Set shortcut description')
        checked(method(shell,17,HRESULT,WSTR,ctypes.c_int32)(str(target),0),'Set shortcut icon')
        iid_file=guid('0000010b-0000-0000-C000-000000000046')
        checked(method(shell,0,HRESULT,ctypes.POINTER(GUID),ctypes.POINTER(PTR))(ctypes.byref(iid_file),ctypes.byref(persist)),'Open shortcut file')
        checked(method(persist,6,HRESULT,WSTR,ctypes.c_int32)(str(link),1),'Save shortcut')
    finally:
        if persist.value:method(persist,2,ctypes.c_uint32)()
        if shell.value:method(shell,2,ctypes.c_uint32)()
        if initialized>=0:ole.CoUninitialize()
