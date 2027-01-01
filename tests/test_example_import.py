"""Exercise actual example PDF/EPUB imports with an isolated rebuilt distribution."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

if os.name == "nt":
    raise SystemExit("Run this isolated test in Linux or WSL to avoid Windows setup changes.")
root = Path(__file__).resolve().parents[1]
exe = root / "dist" / "LINA-Reader-v0.9.4.exe"
assert exe.exists(), "Run python build.py first."
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
origin = "http://127.0.0.1:8765/"
def request(path, body=None, headers=None):
    if isinstance(body,dict):
        body=json.dumps(body).encode();headers={"Content-Type":"application/json",**(headers or {})}
    with opener.open(urllib.request.Request(origin+path,data=body,headers=headers or {}),timeout=15) as r:
        return r.read()
def api(*args,**kw):
    return json.loads(request(*args,**kw))
with socket.socket() as s:
    assert s.connect_ex(("127.0.0.1",8765))!=0, "Port already busy; leave real Reader untouched."
with tempfile.TemporaryDirectory(prefix="lina-public-test-") as t:
    tmp=Path(t);home=tmp/"home";home.mkdir()
    copy=tmp/"bin"/"LINA.exe";copy.parent.mkdir();shutil.copyfile(exe,copy)
    env={**os.environ,"HOME":str(home),"LOCALAPPDATA":str(home/"local"),"LINA_LIBRARY_ROOT":str(tmp/"profile")}
    proc=subprocess.Popen([sys.executable,"-S",str(copy),"--no-browser"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        for i in range(140):
            if proc.poll() is not None:raise RuntimeError(proc.communicate())
            try:
                health=api("api/health");break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("Reader startup timed out")
        assert health["version"]=="0.9.4"
        assert api("api/state")["books"]==[]
        headers={"X-Reader-Epoch":health["epoch"]}
        ids=[]
        for ext in ("pdf","epub","txt"):
            p=root/"examples"/("The Glasshouse at Dawn."+ext)
            raw=p.read_bytes()
            bid=api("api/import",raw,{**headers,"X-File-Name":urllib.parse.quote(p.name)})["id"]
            data=api("api/book?id="+bid)
            assert any("Mira" in page["text"] and "tranquil" in page["text"] for page in data["pages"])
            assert request("api/original?id="+bid)==raw
            ids.append(bid)
            print("PASS example import and original-file preservation:",ext)
        assert len(set(ids))==3 and len(api("api/state")["books"])==3
        sample=(root/"examples"/"dictionary-sample.csv").read_bytes()
        r=api("api/dictionary-import",sample,{**headers,"X-File-Name":"dictionary-sample.csv","X-Dictionary-Source":"en","X-Dictionary-Target":"zh"})
        assert r["imported"]==5 and r["builtin"]==3630
        bid=ids[0];page=api("api/book?id="+bid)["pages"][0]["text"];pos=page.index("tranquil")
        result=api("api/add",{"event":"example-word","word":"tranquil","source":"en","target":"zh","book":bid,"page":0,"a":pos,"b":pos+8,"color":"pink","day":"2027-01-01","defer_translation":True},headers)
        assert result["meaning"]=="宁静的"
        assert len(api("api/state")["words"])==1
        assert "tranquil" in request("Vocabulary.html").decode()
        assert request("api/backup").startswith(b"SQLite format 3\0")
        assert api("api/quit",{},headers)["ok"]
        proc.wait(timeout=12)
        print("PASS re-built EXE, clean initial profile, dictionary, offline word lookup, vocabulary HTML & profile backup")
    finally:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=12)
