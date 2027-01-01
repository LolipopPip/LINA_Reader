import os,sys,time,tempfile,json,pathlib
with tempfile.TemporaryDirectory(prefix='lina09-trans-') as d:
 os.environ['LINA_LIBRARY_ROOT']=d;os.environ['LINA_DATA_DIR']=str(pathlib.Path(d)/'data')
 sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'app'))
 import server as s
 with s.db() as c:
  c.execute('INSERT INTO books(id,title,pages) VALUES(?,?,?)',('book','Synthetic',json.dumps([{'text':'common inventedtoken','label':'Text'}])))
  profile=s.profile_id(c)
 calls=[];fail=[True]
 def fake(word,src,tgt,engine,proxy):
  calls.append((word,src,tgt,engine))
  if fail[0]:raise OSError('simulated network down')
  return 'translated '+word
 s.translate=fake
 client='test-client-123'
 def session(seq,online):
  return s.session_event({'client':client,'action':'open' if seq==1 else 'beat','seq':seq,'profile':profile,'epoch':s.EPOCH,'online':online})
 def mark(wid,word,start):
  return s.add_word({'event':wid,'word':word,'source':'en','target':'zh','book':'book','page':0,'a':start,'b':start+len(word),'segments':[{'page':0,'a':start,'b':start+len(word),'context':word}],'color':'blue','defer_translation':True,'day':'2027-01-01'})
 def meaning(wid):
  with s.db() as c:return c.execute('SELECT meaning FROM words WHERE id=?',(wid,)).fetchone()[0]
 def wait(check,timeout=8):
  end=time.monotonic()+timeout
  while time.monotonic()<end:
   if check():return
   time.sleep(.05)
  raise AssertionError('condition did not complete')
 session(1,False);s.start_translation_worker()
 try:
  a=mark('offline-a','inventedtoken',7);b=mark('offline-b','common',0)
  time.sleep(.3);assert not calls and not meaning(a['id']) and meaning(b['id'])
  session(2,True);wait(lambda:len(calls)>0)
  assert meaning(b['id']) and not meaning(a['id'])
  prev=len(calls);time.sleep(.3);assert len(calls)==prev # network cooldown not hammering
  session(3,False);fail[0]=False;session(4,True)
  wait(lambda:meaning(a['id'])=='translated inventedtoken')
  assert meaning(b['id']) and calls[-1][0]=='inventedtoken'
  assert s.REVISION>0
  print('PASS deterministic translation worker: offline records, no network, local dictionary, provider failure, reconnect & automatic fill')
 finally:s.stop_translation_worker();time.sleep(.1)
