import json, os, pathlib, shutil, socket, subprocess, sys, tempfile, time, urllib.request, zipfile
base=pathlib.Path(__file__).resolve().parent.parent
exe=pathlib.Path(os.environ.get('LINA_TEST_EXE',base/'release'/'LINA-Reader-v0.9.4.exe')).resolve()
if os.name=='nt':raise SystemExit('Run this isolated test in Linux or WSL to avoid Windows registry/setup changes.')
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
url='http://127.0.0.1:8765/'
def req(path,d=None,headers=None):
 if isinstance(d,dict):d=json.dumps(d).encode();headers={'Content-Type':'application/json',**(headers or {})}
 with opener.open(urllib.request.Request(url+path,data=d,headers=headers or {}),timeout=20) as r:return r.read()
def api(*a,**kw):return json.loads(req(*a,**kw))
def boot(path,root,home):
 env={**os.environ,'LINA_LIBRARY_ROOT':str(root),'HOME':str(home),'LOCALAPPDATA':str(home/'local')}
 p=subprocess.Popen([sys.executable,'-S',str(path),'--no-browser'],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 for i in range(150):
  if p.poll() is not None:raise RuntimeError(p.communicate())
  try:
   h=api('api/health');assert h['version']=='0.9.4';return p,h
  except (OSError,ValueError):time.sleep(.07)
 p.terminate();raise RuntimeError('Unable to start test instance')
def quit(p,h):
 api('api/quit',{}, {'X-Reader-Epoch':h['epoch']});p.wait(10)
def upload(h,name,raw,src='en',tgt='zh'):
 return api('api/dictionary-import',raw,{'X-Reader-Epoch':h['epoch'],'X-File-Name':name,'X-Dictionary-Source':src,'X-Dictionary-Target':tgt})
def info(src='en',tgt='zh'):return api('api/dictionary?source='+src+'&target='+tgt)
with socket.socket() as check:
 assert check.connect_ex(('127.0.0.1',8765))!=0,'Port 8765 is occupied; not touching existing profile'
with tempfile.TemporaryDirectory(prefix='lina-dictionary-test-') as tmp:
 root=pathlib.Path(tmp);home=root/'clean-home';home.mkdir();profile=root/'profile';clean_exe=root/'app'/'LINA.exe';clean_exe.parent.mkdir();shutil.copyfile(exe,clean_exe);exe=clean_exe
 p,h=boot(exe,profile,home)
 try:
  assert info()=={'custom':0,'builtin':3630};assert b'+ Dictionary' in req('')
  # Genuine offline simulation: the only reader session reports no Internet.
  state=api('api/state');head={'X-Reader-Epoch':h['epoch']}
  api('api/session',{'client':'offline-test','action':'open','seq':1,'profile':state['profile'],'epoch':h['epoch'],'online':False})
  booktext=b'oxygen celestiflor jazzlark bonjour aardvark'
  bid=api('api/import',booktext,{**head,'X-File-Name':'Test.txt'})['id']
  def add(word,src='en',tgt='zh'):
   a=booktext.decode().index(word)
   return api('api/add',{'event':word+src+tgt,'word':word,'source':src,'target':tgt,'book':bid,'page':0,'a':a,'b':a+len(word),'color':'yellow','defer_translation':True,'day':'2027-01-01'},head)
  assert add('oxygen')['meaning']=='氧气'
  pending=add('celestiflor');assert not pending['meaning']
  result=upload(h,'words.csv','word,meaning,ipa\ncelestiflor,天空花,/tɛst/\njazzlark,爵士鸟,\n'.encode())
  assert result['imported']==2 and result['added']==2 and result['filled']==1,result
  assert add('jazzlark')['meaning']=='爵士鸟'
  assert next(w for w in api('api/state')['words'] if w['id']==pending['id'])['meaning']=='天空花'
  # Duplicate entries replace dictionary meaning but never overwrite an existing reviewed or edited word.
  assert upload(h,'extra.json',json.dumps({'celestiflor':{'meaning':'更新词义'},'aardvark':'土豚'}).encode())['updated']==1
  assert next(w for w in api('api/state')['words'] if w['id']==pending['id'])['meaning']=='天空花'
  # A YAYA-style HTML script is parsed as data only. Extra fields/scripts are ignored.
  yaya=b'<script type="application/json" id="vocabulary-data">{"entries":[{"word":"aardvark","meaning":"new gloss","example":"ignore","ipa":"test"}]}</script><script>alert("never execute")</script>'
  assert upload(h,'dictionary.html',yaya)['updated']==1
  assert add('aardvark')['meaning']=='new gloss'
  assert upload(h,'french.tsv','bonjour\t早上好\n'.encode(),'fr','zh')['custom']==1
  assert add('bonjour','fr','zh')['meaning']=='早上好'
  assert info()['custom']==3 and info('fr','zh')=={'custom':1,'builtin':0}
  # Bad upload does not change data.
  try:upload(h,'invalid.json',b'{"bad":42}')
  except urllib.error.HTTPError as ex:assert ex.code==400
  else:raise AssertionError('Invalid input accepted')
  assert info()['custom']==3
  backup=req('api/backup')
  assert backup[:16]==b'SQLite format 3\0'
  quit(p,h);print('PASS built-in YAYA lookup and custom CSV/JSON/HTML/TSV imports entirely offline; pending words filled; language pairs; invalid input; existing meanings preserved',flush=True)
 finally:
  if p.poll() is None:p.terminate();p.wait()
 p,h=boot(exe,profile,home)
 try:
  assert info()['custom']==3 and info('fr','zh')['custom']==1
  assert {w['word'] for w in api('api/state')['words']}=={'oxygen','celestiflor','jazzlark','aardvark','bonjour'}
  quit(p,h);print('PASS dictionaries persist across restart',flush=True)
 finally:
  if p.poll() is None:p.terminate();p.wait()
 p,h=boot(exe,root/'restored',home)
 try:
  assert info()['custom']==0
  result=api('api/restore',backup,{'X-Reader-Epoch':h['epoch']})
  assert result['ok'] and info()['custom']==3 and info('fr','zh')['custom']==1
  assert req('api/original?id='+bid)==booktext
  quit(p,api('api/health'));print('PASS profile backup/restore includes custom dictionaries and original books',flush=True)
 finally:
  if p.poll() is None:p.terminate();p.wait()
