#!/usr/bin/env python3
"""Build the lightweight Windows x64 launcher offline using vendored dependencies."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / 'dist' / 'LINA-Reader-v0.9.4.exe'
SHEBANG = b'#!pyw.exe -3\n'
MAX_SIZE = 1_000_000
MANIFEST = ROOT / 'build-assets' / 'payload-sha256.json'

def source_path(name):
    if name.startswith('pypdf/') or name == 'typing_extensions.py':
        return ROOT / 'vendor' / name
    return ROOT / name

def build(output, check_official=False):
    official = json.loads(MANIFEST.read_text(encoding='utf-8'))
    # Whitelist the program archive contents. Never crawl a user's app/profile directory.
    launcher = (ROOT/'build-assets'/'launcher-w64.exe').read_bytes()
    if not launcher.startswith(b'MZ'):
        raise RuntimeError('Invalid Windows launcher')
    archive = io.BytesIO()
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,expected in official.items():
            payload = source_path(name).read_bytes()
            if check_official and hashlib.sha256(payload).hexdigest()!=expected:
                raise RuntimeError('Official payload differs: '+name)
            info=ZipInfo(name,date_time=(2027,1,1,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=0o644<<16
            z.writestr(info,payload,compress_type=ZIP_DEFLATED,compresslevel=9)
    result=launcher+SHEBANG+archive.getvalue()
    if len(result)>=MAX_SIZE:
        print('Warning: executable exceeds the 1 MB design target.')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(result)
    with ZipFile(output) as z:
        if z.testzip() is not None or set(z.namelist())!=set(official):
            raise RuntimeError('Archive verification failed')
        for name in official:
            if z.read(name)!=source_path(name).read_bytes():
                raise RuntimeError('Built payload differs: '+name)
    print(f'{output.name}: {len(result):,} bytes')
    print('SHA-256:',hashlib.sha256(result).hexdigest())
    return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT)
    parser.add_argument('--verify-official',action='store_true',help='verify files still match the official v0.9.4 payload before build')
    args=parser.parse_args()
    build(args.output.resolve(),args.verify_official)
