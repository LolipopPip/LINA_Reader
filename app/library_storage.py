"""Stable, user-owned library storage. Only program assets live in the EXE."""
import os, re, sqlite3, tempfile, hashlib, json
from pathlib import Path
from contextlib import closing

APP_ID=0x4c494e41

def home_root():
    override=os.environ.get('LINA_LIBRARY_ROOT')
    if override:return Path(override).expanduser().resolve()
    return (Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local'/'share')/'LINA Reader').resolve()

def inspect_profile(path):
    try:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as c:
            app=c.execute('PRAGMA application_id').fetchone()[0]
            if app not in (0,APP_ID):return None
            tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {'books','words','hits'}<=tables:return None
            count=c.execute('SELECT count(*) FROM books').fetchone()[0]+c.execute('SELECT count(*) FROM words').fetchone()[0]
            return count if count else None
    except Exception:return None

def migrate_initial(exe,root):
    data=root/'data';data.mkdir(parents=True,exist_ok=True);dest=data/'reader.sqlite3'
    record=root/'migration-candidates.json'
    if dest.exists():
        try:return json.loads(record.read_text(encoding='utf-8')) if record.exists() and not inspect_profile(dest) else []
        except Exception:return []
    home=Path.home();parents=[exe.parent,home/'Downloads',home/'Desktop',home/'Documents'];candidates=[]
    adjacent=exe.parent/'data'/'reader.sqlite3'
    if adjacent.resolve()!=dest.resolve() and inspect_profile(adjacent):candidates=[adjacent.resolve()]
    else:
        for base in parents:
            if not base.is_dir():continue
            paths=[base/'data'/'reader.sqlite3',base/'lina-reader'/'data'/'reader.sqlite3']
            try:
                for folder in base.iterdir():
                    if folder.is_dir() and ('lina' in folder.name.lower() or folder.name.lower().startswith('reader')):
                        paths.extend([folder/'data'/'reader.sqlite3',folder/'lina-reader'/'data'/'reader.sqlite3'])
            except OSError:pass
            for p in paths:
                try:
                    p=p.resolve()
                    if p!=dest.resolve() and p not in candidates and inspect_profile(p):candidates.append(p)
                except OSError:pass
    if len(candidates)==1:
        fd,tmp=tempfile.mkstemp(prefix='Migrating-',suffix='.sqlite3',dir=data);os.close(fd);tmp=Path(tmp)
        try:
            with closing(sqlite3.connect(candidates[0].as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(tmp)) as dst:src.backup(dst)
            os.replace(tmp,dest)
        finally:tmp.unlink(missing_ok=True)
        return []
    # Ambiguity: keep all candidates unchanged and show them as recovery choices.
    result=[str(p) for p in candidates]
    if result:record.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    return result

def safe_file_name(name):
    name=str(name).replace('\\','/').rsplit('/',1)[-1]
    name=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',name).strip(' .') or 'Book'
    ext=Path(name).suffix[:16];stem=name[:-len(ext)] if ext else name
    if stem.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}:stem='_'+stem
    return stem[:130]+ext

def book_path(lib,bid,name):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',str(bid)):raise ValueError('Invalid book ID')
    return lib/str(bid)/safe_file_name(name)

def copy_original(lib,bid,name,raw):
    path=book_path(lib,bid,name);path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and path.stat().st_size==len(raw):
        with path.open('rb') as f:
            if hashlib.sha256(f.read()).digest()==hashlib.sha256(raw).digest():return path
    fd,tmp=tempfile.mkstemp(prefix='.writing-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)
    return path
