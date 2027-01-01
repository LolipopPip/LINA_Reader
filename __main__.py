"""LINA Reader Windows GUI archive entry point. No shell or console needed."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import webbrowser
import zipfile

URL = 'http://127.0.0.1:8765/'
FILES = ('server.py', 'index.html', 'pagination.js', 'dictionary.json',
         'stone.webp', 'vocabulary-template.html', 'library_storage.py')


def dialog(message):
    if os.name == 'nt':
        ctypes.windll.user32.MessageBoxW(None, message, 'LINA Reader', 0x10)
    else:
        print(message, file=sys.stderr)


def health():
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(URL+'api/health', timeout=0.6) as r:
            return json.loads(r.read(4096))
    except Exception:
        return None


def occupied():
    with socket.socket() as s:
        s.settimeout(.4)
        return s.connect_ex(('127.0.0.1', 8765)) == 0


def open_reader():
    if '--no-browser' in sys.argv:
        return
    if os.name == 'nt':
        os.startfile(URL)
    else:
        webbrowser.open(URL)


def profile_key(data):
    return hashlib.sha256(os.path.normcase(str(data.resolve())).encode('utf-8')).hexdigest()


def check_running(key, wait=False):
    # Only reopen the same executable's profile; never silently switch profiles.
    for _ in range(30 if wait else 1):
        h = health()
        if h and h.get('launcher') == key and h.get('version') == '0.9.4':
            open_reader()
            return True
        if h:
            raise RuntimeError('Another Reader is running. Close its terminal or use Settings > Quit Reader, then double-click this EXE again.')
        if wait:
            time.sleep(.2)
    if occupied() or wait:
        raise RuntimeError('Port 8765 is in use or Reader is still starting. Close the previous Reader and try again.')
    return False


def run():
    if sys.version_info < (3, 9):
        raise RuntimeError('Python 3.9 or later is required.')
    exe = Path(sys.argv[0]).resolve()
    # Stable path is independent of the EXE's download / installation folder.
    from app.library_storage import home_root, migrate_initial
    library_root = home_root()
    data = library_root / 'data'
    key = profile_key(data)
    mutex = None
    try:
        if os.name == 'nt':
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
            kernel.CreateMutexW.restype = ctypes.c_void_p
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            mutex = kernel.CreateMutexW(None, False, r'Local\LINAReader-8765')
            if not mutex:
                raise OSError(ctypes.get_last_error(), 'Could not initialize Reader')
            if ctypes.get_last_error() == 183:
                check_running(key, wait=True)
                return
        if check_running(key):
            return
        candidates=migrate_initial(exe,library_root)
        data.mkdir(parents=True,exist_ok=True)
        if os.name == 'nt':
            from app.windows_install import installed_path, install_program, ensure_desktop_shortcut
            from app.run_shortcut import register, desktop_path, create_shell_link
            import winreg
            target = installed_path()
            # Install from the downloaded EXE before starting the persistent reader process.
            # The data root is independent of the application directory.
            (library_root/'Library').mkdir(parents=True,exist_ok=True)
            target = install_program(exe,target)
            warnings=[]
            try:
                if not register(target,library_root,winreg):
                    warnings.append('The Run command LINA is already in use.')
            except OSError as e:
                warnings.append('Unable to register the LINA Run command: '+str(e))
            try:
                if not (target.parent/'.desktop-shortcut-created').exists():
                    ensure_desktop_shortcut(target,desktop_path(),create_shell_link)
            except OSError as e:
                warnings.append('Unable to create the desktop shortcut: '+str(e))
            if warnings:
                # Only display setup warnings for a downloaded package, not every normal use.
                if exe!=target.resolve():dialog('LINA Reader installed.\n'+'\n'.join(warnings))
            if exe!=target.resolve():
                # Release the reader mutex before handing off, otherwise the installed process
                # may mistake this short-lived installer for a running reader.
                if mutex:
                    kernel.CloseHandle(mutex);mutex=None
                subprocess.Popen([str(target),*sys.argv[1:]],cwd=str(target.parent),close_fds=True)
                return
        os.environ['LINA_LIBRARY_ROOT']=str(library_root)
        os.environ['LINA_MIGRATION_CANDIDATES']=json.dumps(candidates,ensure_ascii=False)
        os.environ['LINA_DATA_DIR'] = str(data)
        os.environ['LINA_LAUNCHER_KEY'] = key
        os.environ['NO_PROXY'] = '127.0.0.1,localhost'
        with tempfile.TemporaryDirectory(prefix='LINA-Reader-') as temp:
            root = Path(temp)
            with zipfile.ZipFile(exe) as z:
                for name in FILES:
                    (root / name).write_bytes(z.read('app/'+name))
            sys.path.insert(0, str(root))
            import server
            srv = server.ReaderServer(('127.0.0.1', 8765), server.Handler)
            server.ACTIVE_SERVER = srv
            try:
                server.export_task()
                server.start_session_monitor()
                server.start_translation_worker()
                open_reader()
                srv.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.stop_translation_worker()
                srv.server_close()
                server.export_task()
                server.ACTIVE_SERVER = None
    finally:
        if mutex:
            kernel.CloseHandle(mutex)


if __name__ == '__main__':
    # pythonw has no console streams; the old server's print calls must still work.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w', encoding='utf-8')
    try:
        run()
    except Exception as exc:
        try:
            (Path(tempfile.gettempdir()) / 'LINA-Reader-error.log').write_text(traceback.format_exc(), encoding='utf-8')
        except Exception:
            pass
        dialog(str(exc) + '\n\nDetails: LINA-Reader-error.log in your temporary folder.')
        sys.exit(1)
