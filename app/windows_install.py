"""Install a self-contained reader copy; never touch the personal data directory."""
import hashlib
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

def installed_path():
    local=Path(os.environ.get('LOCALAPPDATA') or (Path.home()/'AppData'/'Local'))
    return (local/'Programs'/'LINA Reader'/'LINA.exe').absolute()

def reader_version(path):
    try:
        with zipfile.ZipFile(path) as z:
            names=set(z.namelist())
            if not {'__main__.py','app/server.py','app/library_storage.py','app/index.html','README.txt'}<=names:return None
            if b'LINA Reader' not in z.read('__main__.py')[:300]:return None
            m=re.match(rb'LINA Reader (\d+(?:\.\d+)+)',z.read('README.txt'))
            if m:return tuple(int(x) for x in m[1].split(b'.'))
    except (OSError,zipfile.BadZipFile,KeyError,ValueError):pass
    return None

def file_hash(path):
    with path.open('rb') as f:return hashlib.sha256(f.read()).digest()

def install_program(source, target):
    """Atomically update a known LINA program; older downloads cannot downgrade it."""
    source=Path(source).resolve();target=Path(target).absolute()
    if source==target.resolve():return target
    version=reader_version(source)
    if version is None:raise RuntimeError('Invalid LINA Reader executable.')
    if target.exists() or target.is_symlink():
        if target.is_symlink() or not target.is_file():raise RuntimeError('The LINA program path is already in use.')
        installed=reader_version(target)
        if installed is None:raise RuntimeError('Another file already occupies the LINA program path. Nothing was overwritten.')
        if installed>version:return target
        if file_hash(source)==file_hash(target):return target
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.lina-install-',suffix='.exe',dir=target.parent)
    os.close(fd);tmp=Path(tmp)
    try:
        shutil.copyfile(source,tmp)
        if file_hash(tmp)!=file_hash(source):raise OSError('LINA Reader installation copy did not verify.')
        os.replace(tmp,target)
    finally:tmp.unlink(missing_ok=True)
    return target

def ensure_desktop_shortcut(target,desktop,creator):
    """Create the shortcut once. A deliberately deleted shortcut stays deleted."""
    target=Path(target);desktop=Path(desktop);marker=target.parent/'.desktop-shortcut-created'
    if marker.exists():return None
    desktop.mkdir(parents=True,exist_ok=True)
    for i in range(1,101):
        suffix='' if i==1 else f' ({i})'
        link=desktop/('LINA Reader'+suffix+'.lnk')
        if not link.exists() and not link.is_symlink():break
    else:raise OSError('No free desktop shortcut name.')
    creator(link,target)
    if not link.is_file():raise OSError('Desktop shortcut was not saved.')
    marker.write_text(str(link),encoding='utf-8')
    return link
