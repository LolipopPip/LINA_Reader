from pathlib import Path, PurePosixPath
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from contextlib import contextmanager
import tempfile, shutil, uuid, os
import base64, csv, sqlite3, json, re, zipfile, io, hashlib, threading, urllib.request, urllib.parse, urllib.error, html, webbrowser, sys, mimetypes, posixpath, concurrent.futures, socket, time
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
from datetime import date
from library_storage import home_root, book_path, safe_file_name, copy_original
ROOT=Path(__file__).resolve().parent; DATA=Path(os.environ.get('LINA_DATA_DIR', str(ROOT/'data'))).resolve(); DATA.mkdir(parents=True,exist_ok=True); LIBRARY=home_root()/'Library'; LIBRARY.mkdir(parents=True,exist_ok=True); DB=DATA/'reader.sqlite3'; LOCK=threading.RLock(); MAX=60*1024*1024; MAX_ARCHIVE=2*1024**3; EPOCH=uuid.uuid4().hex; REQUEST=threading.local(); APP_ID=0x4c494e41; SCHEMA=3
REVISION=0; TRANSLATION_WAKE=threading.Event();TRANSLATION_STOP=threading.Event();NETWORK_GENERATION=0
DICT=json.loads((ROOT/'dictionary.json').read_text(encoding='utf-8'))
@contextmanager
def db():
 with LOCK:
  expected=getattr(REQUEST,'epoch',None)
  if expected is not None and expected!=EPOCH: raise ValueError('Profile changed. Reload Reader.')
  c=sqlite3.connect(DB,timeout=20);c.row_factory=sqlite3.Row
  try:
   with c: yield c
  finally: c.close()
def migrate(c):
 c.executescript("""CREATE TABLE IF NOT EXISTS books(id TEXT PRIMARY KEY,title TEXT,pages TEXT,position INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS words(id TEXT PRIMARY KEY,word TEXT,source TEXT,target TEXT,meaning TEXT DEFAULT '',ipa TEXT DEFAULT '',added TEXT,count INTEGER DEFAULT 0,status TEXT DEFAULT 'new'); CREATE TABLE IF NOT EXISTS hits(id INTEGER PRIMARY KEY,word_id TEXT,book TEXT,page INTEGER,a INTEGER,b INTEGER,day TEXT,context TEXT); CREATE INDEX IF NOT EXISTS hits_book ON hits(book,page);""")
 for table,column,definition in [('books','collection',"TEXT DEFAULT ''"),('hits','color',"TEXT DEFAULT 'yellow'"),('hits','event',"TEXT DEFAULT NULL")]:
  if column not in [r[1] for r in c.execute('PRAGMA table_info('+table+')')]: c.execute('ALTER TABLE '+table+' ADD COLUMN '+column+' '+definition)
 c.executescript("""CREATE UNIQUE INDEX IF NOT EXISTS hit_event ON hits(event) WHERE event IS NOT NULL;
 CREATE INDEX IF NOT EXISTS hit_word ON hits(word_id);
 CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY,book TEXT,page INTEGER,a INTEGER,b INTEGER,quote TEXT,body TEXT,color TEXT,day TEXT);
 CREATE TABLE IF NOT EXISTS originals(book TEXT PRIMARY KEY,filename TEXT NOT NULL,content BLOB NOT NULL);
 CREATE TABLE IF NOT EXISTS profile(key TEXT PRIMARY KEY,value TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS review_events(id TEXT PRIMARY KEY,word_id TEXT NOT NULL,correct INTEGER NOT NULL,day TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS review_legacy(word_id TEXT PRIMARY KEY,right INTEGER NOT NULL,wrong INTEGER NOT NULL);""")
 c.execute('INSERT OR IGNORE INTO profile(key,value) VALUES(?,?)',('id',uuid.uuid4().hex))
 c.execute('PRAGMA application_id='+str(APP_ID));c.execute('PRAGMA user_version='+str(SCHEMA))
with db() as c:
 if c.execute('PRAGMA user_version').fetchone()[0]>SCHEMA: raise RuntimeError('This profile requires a newer LINA Reader.')
 migrate(c)
# Extract old embedded originals into the permanent library, never into the EXE.
def externalize_originals(c):
 rows=c.execute('SELECT book,filename FROM originals WHERE length(content)>0').fetchall()
 for row in rows:
  raw=c.execute('SELECT content FROM originals WHERE book=?',(row[0],)).fetchone()[0]
  copy_original(LIBRARY,row[0],row[1],raw)
  c.execute("UPDATE originals SET content=X'' WHERE book=?",(row[0],))
 return len(rows)
with db() as c: migrated_originals=externalize_originals(c)
if migrated_originals:
 try:
  with db() as c: c.execute('VACUUM')
 except sqlite3.Error: pass
PAGE_LENGTHS={}
def page_lengths(c,bid):
 if bid not in PAGE_LENGTHS:
  row=c.execute('SELECT pages FROM books WHERE id=?',(bid,)).fetchone()
  if row is None: raise ValueError('Book not found')
  PAGE_LENGTHS[bid]=[len(x['text'].encode('utf-16-le'))//2 for x in json.loads(row[0])]
 return PAGE_LENGTHS[bid]
def profile_id(c): return c.execute("SELECT value FROM profile WHERE key='id'").fetchone()[0]
def profile_prefs(c):
 row=c.execute("SELECT value FROM profile WHERE key='prefs'").fetchone()
 return json.loads(row[0]) if row else None
def review_data(c):
 stats={}
 for r in c.execute('SELECT l.* FROM review_legacy l JOIN words w ON w.id=l.word_id'): stats[r['word_id']]={'right':r['right'],'wrong':r['wrong']}
 for r in c.execute('SELECT e.word_id,SUM(e.correct) AS right,COUNT(*)-SUM(e.correct) AS wrong FROM review_events e JOIN words w ON w.id=e.word_id GROUP BY e.word_id'):
  v=stats.setdefault(r['word_id'],{'right':0,'wrong':0});v['right']+=r['right'];v['wrong']+=r['wrong']
 return {'stats':stats,'review_ids':[r[0] for r in c.execute('SELECT id FROM review_events')]}
def save_reviews(c,d):
 if d.get('profile')!=profile_id(c): raise ValueError('Review log belongs to another profile.')
 known={r[0] for r in c.execute('SELECT id FROM words')}
 for wid,v in (d.get('legacy') or {}).items():
  if wid in known and isinstance(v,dict):
   right=max(0,min(1000000,int(v.get('right',0))));wrong=max(0,min(1000000,int(v.get('wrong',0))))
   c.execute('INSERT INTO review_legacy VALUES(?,?,?) ON CONFLICT(word_id) DO UPDATE SET right=MAX(right,excluded.right),wrong=MAX(wrong,excluded.wrong)',(wid,right,wrong))
 events=d.get('events') or []
 if not isinstance(events,list) or len(events)>50000: raise ValueError('Invalid review log')
 for e in events:
  if e.get('word_id') in known and isinstance(e.get('id'),str) and 0<len(e['id'])<=100 and e.get('correct') in (0,1,False,True):
   c.execute('INSERT OR IGNORE INTO review_events VALUES(?,?,?,?)',(e['id'],e['word_id'],int(e['correct']),date.fromisoformat(e['day']).isoformat()))
 return review_data(c)
def valid_prefs(v):
 if not isinstance(v,dict): raise ValueError('Invalid settings')
 allowed={'font','size','leading','papercolor','ink','opacity','engine','proxy','source','target','bg','color','last','updated02','bookFilter','readingMode','margin','toolbarHeight','vocabWidth','pageWidth','pageHeight','selectionMode','colorFilter'}
 result={k:x for k,x in v.items() if k in allowed and isinstance(x,(str,int,float,bool))}
 if len(json.dumps(result))>3*1024*1024: raise ValueError('Settings too large')
 if 'bg' in result and not re.match(r'^data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]+$',str(result['bg'])): result.pop('bg')
 if 'proxy' in result:
  u=urllib.parse.urlsplit(str(result['proxy']))
  if u.username or u.password: result.pop('proxy')
 return result
def hit_rows(c): return [dict(r) for r in c.execute("SELECT h.*,COALESCE(b.title,p.value,'Book') AS title,CASE WHEN b.id IS NULL THEN 1 ELSE 0 END AS removed FROM hits h LEFT JOIN books b ON h.book=b.id LEFT JOIN profile p ON p.key='removed-book:'||h.book ORDER BY h.id DESC")]
def vocabulary_data(c): return {'words':wordrows(c),'hits':hit_rows(c),'books':[{ 'id':r['id'],'title':r['title']} for r in c.execute('SELECT id,title FROM books')],'profile':profile_id(c),'epoch':EPOCH,'revision':REVISION,**review_data(c)}
def backup_db(path):
 with db() as source:
  target=sqlite3.connect(path)
  try:
   source.backup(target)
   with target:
    for bid,name in target.execute('SELECT book,filename FROM originals WHERE length(content)=0').fetchall():
     file=book_path(LIBRARY,bid,name)
     if not file.is_file(): raise ValueError('Missing original in Library: '+name)
     target.execute('UPDATE originals SET content=? WHERE book=?',(file.read_bytes(),bid))
  finally: target.close()
def restore_db(path):
 global EPOCH
 with LOCK:
  if getattr(REQUEST,'epoch',None)!=EPOCH: raise ValueError('Profile changed. Reload Reader.')
  src=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
  try:
   src.execute('PRAGMA trusted_schema=OFF')
   if src.execute('PRAGMA application_id').fetchone()[0]!=APP_ID or src.execute('PRAGMA user_version').fetchone()[0]!=SCHEMA: raise ValueError('Not a supported LINA profile archive')
   actual={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
   required={'books','words','hits','notes','originals','profile','review_events','review_legacy'}
   if actual!=required or src.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view')").fetchone(): raise ValueError('Invalid archive schema')
   if src.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('Archive integrity check failed')
   with db() as current:
    for table in required:
     columns=lambda conn: [r[1] for r in conn.execute('PRAGMA table_info('+table+')')]
     if columns(src)!=columns(current): raise ValueError('Incompatible archive table: '+table)
   if not src.execute("SELECT value FROM profile WHERE key='id'").fetchone(): raise ValueError('Missing profile ID')
   prior=DATA/('Before-Restore-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]+'.lina')
   backup_db(prior)
   # Copy all source files before replacing the active metadata.
   for bid,name,raw in src.execute('SELECT book,filename,content FROM originals'):
    if raw: copy_original(LIBRARY,bid,name,raw)
    elif not book_path(LIBRARY,bid,name).is_file(): raise ValueError('Archive is missing original: '+name+'. Use a .lina backup or copy the whole Library folder.')
   dest=sqlite3.connect(DB,timeout=20)
   try:
    src.backup(dest)
    with dest: dest.execute("UPDATE originals SET content=X''")
    try:dest.execute('VACUUM')
    except sqlite3.Error:pass
   finally: dest.close()
   PAGE_LENGTHS.clear(); EPOCH=uuid.uuid4().hex
   return prior.name
  finally: src.close()
COLORS={'yellow','pink','blue','purple','orange','mint','gray'}
class TextParser(HTMLParser):
 def __init__(self): super().__init__(convert_charrefs=True); self.parts=[]; self.skip=0
 def handle_starttag(self,t,a):
  if t in ('script','style','head','svg','noscript'): self.skip+=1
  elif not self.skip and t in ('p','div','section','br','h1','h2','h3','h4','li','blockquote','hr'): self.parts.append('\n\n')
 def handle_endtag(self,t):
  if t in ('script','style','head','svg','noscript') and self.skip: self.skip-=1
  elif not self.skip and t in ('p','div','section','h1','h2','h3','h4','li','blockquote'): self.parts.append('\n\n')
 def handle_data(self,d):
  if not self.skip: self.parts.append(d)
 def text(self): return ''.join(self.parts)
def clean(s):
 s=s.replace('\r','').replace('\u00ad',''); s=re.sub(r'[^\S\n]+',' ',s); s=re.sub(r' *\n *','\n',s); return re.sub(r'\n{3,}','\n\n',s).strip()
def chunks(s,limit=1800):
 s=clean(s); out=[]
 while len(s)>limit:
  cut=max(s.rfind('\n\n',0,limit),s.rfind(' ',int(limit*.75),limit)); cut=cut if cut>int(limit*.5) else limit
  out.append(s[:cut].strip()); s=s[cut:].strip()
 if s: out.append(s)
 return out
def extract(name,raw):
 ext=Path(name).suffix.lower(); pages=[]; title=Path(name).stem
 if ext=='.epub':
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   if sum(i.file_size for i in z.infolist())>250*1024*1024: raise ValueError('EPUB is too large when extracted')
   root=ET.fromstring(z.read('META-INF/container.xml')); opf=next(e.attrib['full-path'] for e in root.iter() if e.tag.endswith('rootfile')); doc=ET.fromstring(z.read(opf)); base=posixpath.dirname(opf)
   manifest={e.attrib['id']:e.attrib['href'] for e in doc.iter() if e.tag.endswith('item') and 'href' in e.attrib and 'id' in e.attrib}; spine=[e.attrib['idref'] for e in doc.iter() if e.tag.endswith('itemref') and 'idref' in e.attrib]; title=next((e.text for e in doc.iter() if e.tag.split('}')[-1]=='title' and e.text),title)
   for idx,k in enumerate(spine,1):
    if k not in manifest: continue
    p=posixpath.normpath(posixpath.join(base,urllib.parse.unquote(manifest[k].split('#')[0]))); parser=TextParser(); parser.feed(z.read(p).decode('utf-8','replace')); pages.extend({'text':x,'label':f'Chapter {idx}'} for x in chunks(parser.text()))
 elif ext=='.pdf':
  try: import pypdf
  except ImportError: raise ValueError('PDF requires pypdf. Run: python -m pip install pypdf')
  doc=pypdf.PdfReader(io.BytesIO(raw))
  for i,p in enumerate(doc.pages,1):
   text=p.extract_text() or ''; text=re.sub(r'(?<!\n)\n(?!\n)',' ',text); pages.extend({'text':x,'label':f'PDF page {i}'} for x in chunks(text))
 elif ext in ('.txt','.md','.markdown'):
  text=raw.decode('utf-8-sig','replace'); pages=[{'text':x,'label':'Text'} for x in chunks(text)]
 else: raise ValueError('Supported formats: EPUB, PDF, TXT, MD')
 if not pages: raise ValueError('No extractable text. Scanned PDFs and DRM are not supported.')
 return title,pages

def wordrows(c): return [dict(r) for r in c.execute('SELECT * FROM words ORDER BY rowid DESC')]
def export_html():
 with LOCK,db() as c:
  payload=json.dumps(vocabulary_data(c),ensure_ascii=False).replace('<','\\u003c')
  return (ROOT/'vocabulary-template.html').read_text(encoding='utf-8').replace('__VOCAB_DATA__',payload)
def write_export():
 with LOCK:
  content=export_html(); dest=DATA/'Vocabulary.html'; tmp=DATA/'Vocabulary.tmp'
  tmp.write_text(content,encoding='utf-8'); tmp.replace(dest)
def request_json(url,proxy='',timeout=6):
 # Default: Python/OS proxy settings. Explicit proxy is app-only and optional.
 if proxy:
  u=urllib.parse.urlsplit(proxy)
  if u.scheme not in ('http','https') or not u.hostname or not u.port or u.username or u.password: raise ValueError('Use an HTTP proxy URL such as http://127.0.0.1:7890')
  opener=urllib.request.build_opener(urllib.request.ProxyHandler({'http':proxy,'https':proxy}))
 else: opener=urllib.request.build_opener()
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
 with opener.open(req,timeout=timeout) as r: return json.load(r)
def translate_one(q,src,tgt,engine,proxy=''):
 if src==tgt: return q
 if engine in ('google','google-alt'):
  host='translate.googleapis.com' if engine=='google' else 'translate.google.com'
  url='https://'+host+'/translate_a/single?'+urllib.parse.urlencode({'client':'gtx','sl':src,'tl':'zh-CN' if tgt=='zh' else tgt,'dt':'t','q':q})
  data=request_json(url,proxy); result=''.join(x[0] or '' for x in data[0])
 elif engine=='mymemory':
  url='https://api.mymemory.translated.net/get?'+urllib.parse.urlencode({'q':q,'langpair':src+'|'+('zh-CN' if tgt=='zh' else tgt)})
  data=request_json(url,proxy)
  if int(data.get('responseStatus',0))!=200: raise ValueError('MyMemory: '+str(data.get('responseDetails') or 'quota/service error')[:150])
  result=html.unescape(data['responseData']['translatedText'])
  if 'MYMEMORY WARNING' in result.upper(): raise ValueError('MyMemory quota reached')
 else: raise ValueError('No local dictionary entry')
 if not result.strip(): raise ValueError('Empty translation')
 return result
LAST_PROVIDER={}
def translate(q,src,tgt,engine,proxy=''):
 if engine=='offline': raise ValueError('No local dictionary entry')
 if engine!='auto': return translate_one(q,src,tgt,engine,proxy)
 order=['google','mymemory','google-alt']
 previous=LAST_PROVIDER.get(proxy)
 if previous in order: order.remove(previous);order.insert(0,previous)
 errors=[]
 for provider in order:
  try:
   result=translate_one(q,src,tgt,provider,proxy);LAST_PROVIDER[proxy]=provider;return result
  except Exception as e: errors.append(provider+': '+str(e)[:180])
 raise ValueError(' | '.join(errors))
def norm_word(word):
 return re.sub(r'\s+',' ',word.strip()).casefold()
def dictionary_prefix(src,tgt):
 if not all(isinstance(x,str) and re.fullmatch('[a-zA-Z-]{2,12}',x) for x in (src,tgt)):raise ValueError('Invalid dictionary languages')
 return 'dictionary:'+src.lower()+':'+tgt.lower()+':'
def dictionary_count(c,prefix):
 return c.execute('SELECT COUNT(*) FROM profile WHERE key>=? AND key<?',(prefix,prefix[:-1]+';')).fetchone()[0]
def dictionary_info(src,tgt):
 prefix=dictionary_prefix(src,tgt)
 with db() as c: count=dictionary_count(c,prefix)
 return {'custom':count,'builtin':len(DICT) if (src,tgt)==('en','zh') else 0}
class DictionaryHTML(HTMLParser):
 # Parse embedded JSON data only. No scripts are ever executed or imported.
 def __init__(self):
  super().__init__(convert_charrefs=False);self.active=False;self.parts=[];self.payload=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='script' and a.get('type','').lower()=='application/json' and a.get('id') in ('vocabulary-data','data'):
   self.active=True;self.parts=[]
 def handle_data(self,data):
  if self.active:self.parts.append(data)
 def handle_endtag(self,tag):
  if tag=='script' and self.active:
   self.active=False;self.payload=''.join(self.parts)
def parse_dictionary(filename,raw,src,tgt):
 if not raw:raise ValueError('Empty dictionary file')
 try:text=raw.decode('utf-8-sig')
 except UnicodeError:raise ValueError('Save the dictionary as UTF-8 and try again.')
 ext=Path(filename).suffix.lower()
 if ext in ('.html','.htm'):
  parser=DictionaryHTML();parser.feed(text);parser.close()
  if not parser.payload:raise ValueError('No YAYA or LINA vocabulary data found in HTML.')
  text=parser.payload;ext='.json'
 if ext=='.json':
  try:obj=json.loads(text)
  except ValueError:raise ValueError('Invalid dictionary JSON.')
  if isinstance(obj,dict) and isinstance(obj.get('entries'),list):obj=obj['entries']
  elif isinstance(obj,dict) and isinstance(obj.get('words'),list):obj=obj['words']
  if isinstance(obj,dict):
   rows=({'word':k,'meaning':v} if isinstance(v,str) else {'word':k,**v} if isinstance(v,dict) else {} for k,v in obj.items())
  elif isinstance(obj,list):rows=iter(obj)
  else:raise ValueError('JSON must contain a word map or entries list.')
 elif ext in ('.csv','.tsv','.txt'):
  delimiter='\t' if ext=='.tsv' or (ext=='.txt' and '\t' in text.partition('\n')[0]) else ','
  reader=csv.reader(io.StringIO(text),delimiter=delimiter)
  first=next(reader,[])
  names=[v.strip().lower() for v in first]
  word_names=('word','term','headword','source_word')
  meaning_names=('meaning','translation','definition','gloss')
  wi=next((i for i,v in enumerate(names) if v in word_names),None)
  mi=next((i for i,v in enumerate(names) if v in meaning_names),None)
  if wi is not None and mi is not None:
   ix={n:i for i,n in enumerate(names)}
   def row_iter():
    for row in reader:
     if len(row)<=max(wi,mi):continue
     yield {'word':row[wi],'meaning':row[mi],**{k:row[ix[k]] for k in ('ipa','source','target') if k in ix and ix[k]<len(row)}}
  else:
   def row_iter():
    import itertools
    for row in itertools.chain([first],reader):
     if len(row)>=2:yield {'word':row[0],'meaning':row[1],'ipa':row[2] if len(row)>2 else ''}
  rows=row_iter()
 else:raise ValueError('Choose a JSON, CSV, TSV, TXT, or YAYA/LINA HTML dictionary.')
 entries={};skipped=0
 for row in rows:
  if not isinstance(row,dict):skipped+=1;continue
  if (row.get('source') and row['source']!=src) or (row.get('target') and row['target']!=tgt):skipped+=1;continue
  word=row.get('word',row.get('term',''));meaning=row.get('meaning',row.get('translation',row.get('definition','')));ipa=row.get('ipa','')
  if not isinstance(word,str) or not isinstance(meaning,str) or not word.strip() or not meaning.strip() or len(word)>500 or len(meaning)>3000:skipped+=1;continue
  entries[norm_word(word)]={'meaning':meaning.strip(),'ipa':ipa.strip()[:300] if isinstance(ipa,str) else ''}
  if len(entries)>200000:raise ValueError('A dictionary may contain up to 200,000 unique entries.')
 if not entries:raise ValueError('No valid word-and-meaning entries found for this language pair.')
 return entries,skipped
def import_dictionary(filename,raw,src,tgt):
 prefix=dictionary_prefix(src,tgt); entries,skipped=parse_dictionary(filename,raw,src,tgt)
 with db() as c:
  before=dictionary_count(c,prefix)
  c.executemany('INSERT OR REPLACE INTO profile(key,value) VALUES(?,?)',((prefix+w,json.dumps(v,ensure_ascii=False,separators=(',',':'))) for w,v in entries.items()))
  filled=0
  for r in c.execute("SELECT id,word FROM words WHERE source=? AND target=? AND meaning=''",(src,tgt)).fetchall():
   entry=entries.get(norm_word(r['word']))
   if entry:
    c.execute("UPDATE words SET meaning=?,ipa=CASE WHEN ipa='' THEN ? ELSE ipa END WHERE id=? AND meaning=''",(entry['meaning'],entry['ipa'],r['id']));filled+=1
  count=dictionary_count(c,prefix)
 if filled:safe_export()
 TRANSLATION_WAKE.set()
 return {'imported':len(entries),'added':count-before,'updated':len(entries)-(count-before),'skipped':skipped,'filled':filled,'custom':count,'builtin':len(DICT) if (src,tgt)==('en','zh') else 0}
def local_entry(word,src,tgt,c=None):
 normalized=norm_word(word);key=dictionary_prefix(src,tgt)+normalized
 if c is None:
  with db() as conn:return local_entry(word,src,tgt,conn)
 row=c.execute('SELECT value FROM profile WHERE key=?',(key,)).fetchone()
 if row:
  try:
   entry=json.loads(row[0])
   if isinstance(entry,dict) and entry.get('meaning'):return entry
  except (ValueError,TypeError):pass
 return DICT.get(normalized,{}) if src=='en' and tgt=='zh' else {}
def start_translation_worker():
 def run():
  failures=0;cooldown=0;generation=-1;config=None;retry={}
  while not TRANSLATION_STOP.is_set():
   TRANSLATION_WAKE.wait(2);TRANSLATION_WAKE.clear()
   if TRANSLATION_STOP.is_set():break
   try:
    with SESSION_LOCK: online=any(SESSION_ONLINE.get(client,True) for client in SESSIONS);gen=NETWORK_GENERATION
    with db() as c:
     prefs=profile_prefs(c) or {};engine=prefs.get('engine','auto');proxy=str(prefs.get('proxy','')).strip();epoch=EPOCH
     pending=[dict(r) for r in c.execute("SELECT id,word,source,target FROM words WHERE meaning='' ORDER BY rowid DESC")]
    if config!=(engine,proxy,epoch) or gen!=generation:
     retry.clear();failures=0;cooldown=0;config=(engine,proxy,epoch);generation=gen
    now=time.monotonic()
    # Local dictionary is instant, even when translation providers are in cooldown.
    candidate=None;entry=None
    with db() as c:
     for w in pending:
      candidate_local=local_entry(w['word'],w['source'],w['target'],c)
      if candidate_local.get('meaning'):candidate=w;entry=candidate_local;break
    if candidate is None:
     if not online or engine=='offline' or now<cooldown:continue
     candidate=next((w for w in pending if retry.get(w['id'],0)<=now),None)
    if candidate is None:continue
    try:
     meaning=entry['meaning'] if entry else translate(candidate['word'],candidate['source'],candidate['target'],engine,proxy)
     if not meaning.strip():raise ValueError('Empty translation')
    except Exception:
     failures+=1;cooldown=time.monotonic()+min(60,8*(2**min(failures,3)));retry[candidate['id']]=cooldown+5
     continue
    if TRANSLATION_STOP.is_set():break
    with LOCK:
     if EPOCH!=epoch:continue
     with db() as c:
      result=c.execute("UPDATE words SET meaning=?,ipa=CASE WHEN ipa='' THEN ? ELSE ipa END WHERE id=? AND meaning=''",(meaning[:3000],(entry or {}).get('ipa',''),candidate['id']))
      updated=result.rowcount
     if updated:safe_export()
    retry.pop(candidate['id'],None);failures=0;cooldown=0;TRANSLATION_WAKE.set()
   except Exception:
    if TRANSLATION_STOP.wait(2):break
 threading.Thread(target=run,name='LINA-translation',daemon=True).start()
def stop_translation_worker():
 TRANSLATION_STOP.set();TRANSLATION_WAKE.set()
def test_network(proxy):
 def probe(p):
  t=time.monotonic()
  try: return {'provider':p,'ok':True,'result':translate_one('hello','en','zh',p,proxy),'ms':round((time.monotonic()-t)*1000)}
  except Exception as e: return {'provider':p,'ok':False,'error':str(e)[:250]}
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: return list(pool.map(probe,['google','google-alt','mymemory']))
EXPORT_TIMER=None
def export_task():
 try: write_export()
 except Exception as e: print('Vocabulary export pending: '+str(e),flush=True)
def safe_export():
 global EXPORT_TIMER,REVISION
 with LOCK:
  REVISION+=1;TRANSLATION_WAKE.set()
  if EXPORT_TIMER: EXPORT_TIMER.cancel()
  EXPORT_TIMER=threading.Timer(.65,export_task);EXPORT_TIMER.daemon=True;EXPORT_TIMER.start()
def decode_cover(value):
 # Accept only bounded raster-image data; the browser creates a small thumbnail.
 if not isinstance(value,str) or len(value)>1400000: raise ValueError('Cover is too large')
 m=re.fullmatch(r'data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)',value)
 if not m: raise ValueError('Choose a JPEG, PNG or WebP image')
 try: raw=base64.b64decode(m[2],validate=True)
 except (ValueError,TypeError): raise ValueError('Invalid cover image')
 kind=m[1]
 valid={'jpeg':raw.startswith(b'\xff\xd8\xff'),'png':raw.startswith(b'\x89PNG\r\n\x1a\n'),'webp':raw.startswith(b'RIFF') and raw[8:12]==b'WEBP'}
 if not raw or len(raw)>1024*1024 or not valid[kind]: raise ValueError('Invalid cover image')
 return raw,'image/'+kind
def shelf_rows(c):
 result=[]
 for r in c.execute('SELECT b.id,b.title,b.position,b.collection,o.filename FROM books b LEFT JOIN originals o ON b.id=o.book ORDER BY b.rowid DESC'):
  d=dict(r);name=d.pop('filename');countkey='total:'+d['id'];saved=c.execute('SELECT value FROM profile WHERE key=?',(countkey,)).fetchone();
  if saved is None:
   total=len(page_lengths(c,d['id']));c.execute('INSERT OR REPLACE INTO profile VALUES(?,?)',(countkey,str(total)))
  else:total=int(saved[0])
  rev=c.execute('SELECT value FROM profile WHERE key=?',('cover-rev:'+d['id'],)).fetchone()
  d['cover_rev']=rev[0] if rev else ''
  d['total']=total;d['has_original']=bool(name and book_path(LIBRARY,d['id'],name).is_file());result.append(d)
 return result
def save_prefs(d,merge=False):
 with db() as c:
  if d.get('profile')!=profile_id(c):raise ValueError('Profile changed. Reload Reader.')
  stamp=int(d.get('prefsStamp',0) or 0)
  saved=c.execute("SELECT value FROM profile WHERE key='prefs-ts'").fetchone()
  if stamp and saved and int(saved[0])>stamp:return {'ok':True,'older':True}
  value=valid_prefs(d['prefs'])
  if merge:
   prior=profile_prefs(c) or {};prior.update(value);value=prior
   if d.get('clear_bg'):value.pop('bg',None)
  c.execute('INSERT INTO profile(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('prefs',json.dumps(valid_prefs(value),ensure_ascii=False)))
  if stamp:c.execute('INSERT INTO profile(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('prefs-ts',str(stamp)))
 TRANSLATION_WAKE.set()
 return {'ok':True}
def remove_book(d):
 bid=d.get('id');keep=d.get('keep_vocabulary')
 if not isinstance(bid,str) or not isinstance(keep,bool):raise ValueError('Invalid removal option')
 staged=None;original=None
 with LOCK:
  try:
   with db() as c:
    row=c.execute('SELECT title FROM books WHERE id=?',(bid,)).fetchone()
    if not row:raise ValueError('Book not found')
    file=c.execute('SELECT filename FROM originals WHERE book=?',(bid,)).fetchone()
    if file:
     original=book_path(LIBRARY,bid,file[0])
     if original.is_file():
      staged=original.with_name('.lina-removing-'+uuid.uuid4().hex);os.replace(original,staged)
    if keep:
     c.execute('INSERT OR REPLACE INTO profile VALUES(?,?)',('removed-book:'+bid,row[0]))
    else:
     events={}
     for h in c.execute('SELECT word_id,event,id FROM hits WHERE book=?',(bid,)):
      events.setdefault(h['word_id'],set()).add(h['event'].split(':',1)[0] if h['event'] else 'legacy:'+str(h['id']))
     c.execute('DELETE FROM hits WHERE book=?',(bid,))
     for wid,ids in events.items():
      if c.execute('SELECT 1 FROM hits WHERE word_id=? LIMIT 1',(wid,)).fetchone():
       c.execute('UPDATE words SET count=MAX(1,count-?) WHERE id=?',(len(ids),wid))
      else:
       for table in ('words','review_events','review_legacy'):
        c.execute('DELETE FROM '+table+' WHERE '+('id' if table=='words' else 'word_id')+'=?',(wid,))
     c.execute('DELETE FROM profile WHERE key=?',('removed-book:'+bid,))
    c.execute('DELETE FROM notes WHERE book=?',(bid,))
    c.execute('DELETE FROM originals WHERE book=?',(bid,))
    c.execute('DELETE FROM books WHERE id=?',(bid,))
    for prefix in ('total:','position:','position-ts:','cover:','cover-rev:'):
     c.execute('DELETE FROM profile WHERE key=?',(prefix+bid,))
   PAGE_LENGTHS.pop(bid,None)
  except Exception:
   if staged and staged.exists():os.replace(staged,original)
   raise
  if staged:
   try:staged.unlink()
   except OSError:pass
   try:original.parent.rmdir()
   except OSError:pass
  safe_export()
 return {'ok':True}
def save_position(d):
 with db() as c:
  lengths=page_lengths(c,d['book']);page=max(0,min(int(d['page']),len(lengths)-1));off=max(0,min(int(d.get('offset',0)),lengths[page]))
  stamp=int(d.get('stamp',0) or 0);stampkey='position-ts:'+d['book']
  saved=c.execute('SELECT value FROM profile WHERE key=?',(stampkey,)).fetchone()
  if stamp and saved and int(saved[0])>stamp: return {'ok':True,'older':True}
  c.execute('UPDATE books SET position=? WHERE id=?',(page,d['book']))
  c.execute('INSERT INTO profile(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('position:'+d['book'],str(off)))
  if stamp:c.execute('INSERT INTO profile(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(stampkey,str(stamp)))
 return {'ok':True}
def save_note(d):
 color=d.get('color','yellow')
 if color not in COLORS:color='yellow'
 body=str(d['body']).strip()[:10000]
 if not body:raise ValueError('Note is empty')
 with db() as c:
  if not c.execute('SELECT 1 FROM books WHERE id=?',(d['book'],)).fetchone():raise ValueError('Book not found')
  c.execute('INSERT INTO notes(id,book,page,a,b,quote,body,color,day) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body,color=excluded.color',(d['id'],d['book'],int(d['page']),int(d.get('a',-1)),int(d.get('b',-1)),str(d.get('quote',''))[:500],body,color,str(d.get('day',date.today().isoformat()))))
  return dict(c.execute('SELECT * FROM notes WHERE id=?',(d['id'],)).fetchone())
def add_word(d):
 word=d['word'].strip(); src=d['source']; tgt=d['target']; day=d.get('day',date.today().isoformat()); day=date.fromisoformat(day).isoformat()
 if not word or len(word)>500 or not re.fullmatch('[a-zA-Z-]{2,12}',src) or not re.fullmatch('[a-zA-Z-]{2,12}',tgt): raise ValueError('Invalid word or language')
 normalized=re.sub(r'\s+',' ',word).casefold(); wid=hashlib.sha256((src+'|'+tgt+'|'+normalized).encode()).hexdigest()[:24]; local=local_entry(word,src,tgt)
 with LOCK:
  with db() as c:
   if not c.execute('SELECT 1 FROM books WHERE id=?',(d['book'],)).fetchone():raise ValueError('Book not found')
   c.execute('INSERT OR IGNORE INTO words(id,word,source,target,meaning,ipa,added) VALUES(?,?,?,?,?,?,?)',(wid,word,src,tgt,local.get('meaning',''),local.get('ipa',''),day))
   event=d.get('event'); color=d.get('color','yellow')
   if color not in COLORS: color='yellow'
   existing=c.execute('SELECT id FROM hits WHERE event=?',(event,)).fetchone() if event else None
   if not existing:
    segments=d.get('segments') or [d]
    if not isinstance(segments,list) or not 1<=len(segments)<=20: raise ValueError('Invalid selection segments')
    if d.get('segments'):
     lengths=page_lengths(c,d['book'])
     for seg in segments:
      page=int(seg['page']);a=int(seg['a']);b=int(seg['b'])
      if not 0<=page<len(lengths) or not 0<=a<b<=lengths[page]: raise ValueError('Invalid source coordinates')
    c.execute('UPDATE words SET count=count+1 WHERE id=?',(wid,))
    for i,seg in enumerate(segments):
     subevent=(event if i==0 else event+':'+str(i)) if event else None
     c.execute('INSERT INTO hits(word_id,book,page,a,b,day,context,color,event) VALUES(?,?,?,?,?,?,?,?,?)',(wid,d['book'],int(seg['page']),int(seg['a']),int(seg['b']),day,str(seg.get('context',''))[:1000],color,subevent))
   r=dict(c.execute('SELECT * FROM words WHERE id=?',(wid,)).fetchone())
  safe_export()
 return r
LAUNCHER_KEY=os.environ.get('LINA_LAUNCHER_KEY','')
ACTIVE_SERVER=None
SESSION_LOCK=threading.Lock(); SESSIONS={}; SESSION_ONLINE={}; SESSION_ORDER={}; SESSION_SEEN=False; LAST_CLOSE=None; NEW_PAGE_UNTIL=0; STARTED=time.monotonic(); STOPPING=False
CLOSE_GRACE=5; LEASE_TTL=900; STARTUP_GRACE=120
def session_event(d):
 global SESSION_SEEN,LAST_CLOSE,NEW_PAGE_UNTIL,NETWORK_GENERATION
 client=d.get('client');action=d.get('action')
 if not isinstance(client,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{8,100}',client) or action not in ('open','beat','close','flush'):raise ValueError('Invalid reader session')
 with SESSION_LOCK:
  SESSION_SEEN=True
  order=int(d.get('seq',0));prior=SESSION_ORDER.get(client,-1)
  if order>=prior:
   SESSION_ORDER[client]=order
   if action=='close': SESSIONS.pop(client,None);SESSION_ONLINE.pop(client,None);LAST_CLOSE=time.monotonic()
   else:
    online=d.get('online',True) is not False
    if online and (SESSION_ONLINE.get(client) is False or d.get('reconnect') is True):NETWORK_GENERATION+=1;TRANSLATION_WAKE.set()
    if SESSION_ONLINE.get(client)!=online:TRANSLATION_WAKE.set()
    SESSION_ONLINE[client]=online;SESSIONS[client]=time.monotonic();LAST_CLOSE=None;NEW_PAGE_UNTIL=0
 # Each position and event is persisted independently; duplicate beacons are idempotent.
 errors=[]
 if d.get('position'):
  try:save_position(d['position'])
  except Exception as e:errors.append(str(e))
 if d.get('prefs') is not None:
  try:save_prefs(d,merge=True)
  except Exception as e:errors.append(str(e))
 for mark in (d.get('queue') or [])[:100]:
  try:add_word(mark)
  except Exception as e:errors.append(str(e))
 if d.get('note'):
  try:save_note(d['note'])
  except Exception as e:errors.append(str(e))
 if d.get('reviews'):
  try:
   with db() as c:save_reviews(c,{'profile':d['profile'],'events':d['reviews']})
   safe_export()
  except Exception as e:errors.append(str(e))
 return {'ok':not errors,'errors':errors}
def start_session_monitor():
 def watch():
  global STOPPING
  while ACTIVE_SERVER is not None and not STOPPING:
   time.sleep(.5);now=time.monotonic()
   with SESSION_LOCK:
    for client,t in list(SESSIONS.items()):
     if now-t>LEASE_TTL:SESSIONS.pop(client,None);SESSION_ONLINE.pop(client,None)
    ready=(not SESSIONS and now>=NEW_PAGE_UNTIL and ((LAST_CLOSE is not None and now-LAST_CLOSE>CLOSE_GRACE) or (SESSION_SEEN and LAST_CLOSE is None) or (not SESSION_SEEN and now-STARTED>STARTUP_GRACE)))
    if ready:STOPPING=True
   if ready and ACTIVE_SERVER is not None:
    ACTIVE_SERVER.shutdown();return
 threading.Thread(target=watch,daemon=True).start()
class ReaderServer(ThreadingHTTPServer):
 daemon_threads=False
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a): pass
 def valid_host(self): return self.headers.get('Host','').split(':')[0] in ('127.0.0.1','localhost')
 def send(self,data,ctype='application/json; charset=utf-8',code=200):
  if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
  self.send_response(code); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers();
  try: self.wfile.write(data)
  except (BrokenPipeError,ConnectionResetError): pass
 def download_file(self,path,name):
  self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(path.stat().st_size));self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+urllib.parse.quote(name));self.send_header('Cache-Control','no-store');self.end_headers()
  try:
   with path.open('rb') as f: shutil.copyfileobj(f,self.wfile,1024*1024)
  except (BrokenPipeError,ConnectionResetError): pass
 def do_GET(self):
  global NEW_PAGE_UNTIL
  try:
   if not self.valid_host(): return self.send({'error':'Invalid host'},code=403)
   u=urllib.parse.urlsplit(self.path); path=u.path; q=urllib.parse.parse_qs(u.query)
   if path=='/api/dictionary':return self.send(dictionary_info(q.get('source',['en'])[0],q.get('target',['zh'])[0]))
   if path=='/api/health': return self.send({'ok':True,'version':'0.9.4','epoch':EPOCH,'launcher':LAUNCHER_KEY,'revision':REVISION})
   if path=='/pagination.js': return self.send((ROOT/'pagination.js').read_bytes(),'application/javascript; charset=utf-8')
   if path=='/stone.webp': return self.send((ROOT/'stone.webp').read_bytes(),'image/webp')
   if path=='/':
    with SESSION_LOCK:
     if LAST_CLOSE is not None:NEW_PAGE_UNTIL=time.monotonic()+15
    return self.send((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
   if path in ('/vocabulary','/Vocabulary.html'):
    if path=='/vocabulary':
     with SESSION_LOCK:
      if LAST_CLOSE is not None:NEW_PAGE_UNTIL=time.monotonic()+15
    return self.send(export_html().encode('utf-8'),'text/html; charset=utf-8')
   if path=='/api/backup':
    fd,tmp=tempfile.mkstemp(suffix='.lina',dir=DATA)
    os.close(fd);tmp=Path(tmp)
    try:
     backup_db(tmp);return self.download_file(tmp,'LINA-Profile-'+date.today().isoformat()+'.lina')
    finally: tmp.unlink(missing_ok=True)
   with db() as c:
    if path=='/api/state': return self.send({**vocabulary_data(c),'books':shelf_rows(c),'prefs':profile_prefs(c),'library':str(LIBRARY),'migration_candidates':json.loads(os.environ.get('LINA_MIGRATION_CANDIDATES','[]'))})
    if path=='/api/vocabulary-state':return self.send(vocabulary_data(c))
    if path=='/api/profile': return self.send({'profile':profile_id(c),'epoch':EPOCH,'prefs':profile_prefs(c)})
    if path=='/api/cover':
     row=c.execute('SELECT value FROM profile WHERE key=?',('cover:'+q.get('id',[''])[0],)).fetchone()
     if not row: return self.send({'error':'No cover'},code=404)
     raw,kind=decode_cover(row[0]);return self.send(raw,kind)
    if path=='/api/original':
     original=c.execute('SELECT filename FROM originals WHERE book=?',(q['id'][0],)).fetchone()
     if not original: return self.send({'error':'Original file not stored. Re-import the same file to attach it.'},code=404)
     path=book_path(LIBRARY,q['id'][0],original['filename'])
     if not path.is_file():return self.send({'error':'Original file missing from Library.'},code=404)
     return self.download_file(path,original['filename'])
    if path=='/api/book':
     r=c.execute('SELECT * FROM books WHERE id=?',(q['id'][0],)).fetchone();
     if r is None: return self.send({'error':'Book not found'},code=404)
     saved=c.execute('SELECT value FROM profile WHERE key=?',('position:'+r['id'],)).fetchone();offset=int(saved[0]) if saved else 0
     pages=json.loads(r['pages']);PAGE_LENGTHS[r['id']]=[len(x['text'].encode('utf-16-le'))//2 for x in pages]
     return self.send({'id':r['id'],'title':r['title'],'position':r['position'],'offset':offset,'pages':pages,'hits':[dict(h) for h in c.execute('SELECT * FROM hits WHERE book=? ORDER BY id',(r['id'],))],'notes':[dict(h) for h in c.execute('SELECT * FROM notes WHERE book=? ORDER BY rowid DESC',(r['id'],))]})
   self.send({'error':'not found'},code=404)
  except Exception as e: self.send({'error':str(e)},code=400)
 def do_POST(self):
  try:
   if not self.valid_host(): return self.send({'error':'Invalid host'},code=403)
   if self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')): return self.send({'error':'origin denied'},code=403)
   path=urllib.parse.urlsplit(self.path).path
   REQUEST.epoch=self.headers.get('X-Reader-Epoch')
   if path!='/api/session' and REQUEST.epoch!=EPOCH: return self.send({'error':'Profile changed. Reload Reader.'},code=409)
   n=int(self.headers.get('Content-Length','0'))
   if n<0: raise ValueError('Invalid upload')
   if path=='/api/restore':
    if not 0<n<=MAX_ARCHIVE: raise ValueError('Profile archive must be under 2 GB')
    fd,tmp=tempfile.mkstemp(suffix='.lina',dir=DATA);os.close(fd);tmp=Path(tmp)
    try:
     with tmp.open('wb') as f:
      remain=n
      while remain:
       chunk=self.rfile.read(min(remain,1024*1024))
       if not chunk: raise ValueError('Incomplete archive')
       f.write(chunk);remain-=len(chunk)
     prior=restore_db(tmp);safe_export();return self.send({'ok':True,'previous':prior,'epoch':EPOCH})
    finally: tmp.unlink(missing_ok=True)
   if n>MAX: raise ValueError('File exceeds 60 MB')
   raw=self.rfile.read(n)
   if path=='/api/dictionary-import':
    name=safe_file_name(urllib.parse.unquote(self.headers.get('X-File-Name','dictionary.json')))
    return self.send(import_dictionary(name,raw,self.headers.get('X-Dictionary-Source','en'),self.headers.get('X-Dictionary-Target','zh')))
   if path=='/api/import':
    name=safe_file_name(urllib.parse.unquote(self.headers.get('X-File-Name','book.txt'))); bid=hashlib.sha256(raw).hexdigest()[:24]
    with db() as c: old=c.execute('SELECT id FROM books WHERE id=?',(bid,)).fetchone();original=c.execute('SELECT filename FROM originals WHERE book=?',(bid,)).fetchone()
    if not old:title,pages=extract(name,raw)
    name=original[0] if original else name
    copy_original(LIBRARY,bid,name,raw)
    with db() as c:
     if not old:
      c.execute('INSERT OR IGNORE INTO books(id,title,pages) VALUES(?,?,?)',(bid,title,json.dumps(pages,ensure_ascii=False)));PAGE_LENGTHS[bid]=[len(x['text'].encode('utf-16-le'))//2 for x in pages];c.execute('INSERT OR REPLACE INTO profile VALUES(?,?)',('total:'+bid,str(len(pages))))
     c.execute("INSERT OR IGNORE INTO originals(book,filename,content) VALUES(?,?,X'')",(bid,name))
    return self.send({'id':bid})
   d=json.loads(raw)
   if path=='/api/session':
    REQUEST.epoch=d.get('epoch')
    if REQUEST.epoch!=EPOCH:return self.send({'error':'Profile changed. Reload Reader.'},code=409)
    return self.send(session_event(d))
   if path=='/api/open-library':
    if os.name!='nt':return self.send({'path':str(LIBRARY)})
    os.startfile(str(LIBRARY));return self.send({'path':str(LIBRARY)})
   if path=='/api/quit':
    if not LAUNCHER_KEY or ACTIVE_SERVER is None: raise ValueError('Quit is available in the EXE edition.')
    self.send({'ok':True})
    threading.Thread(target=ACTIVE_SERVER.shutdown,daemon=True).start()
    return
   if path=='/api/prefs': return self.send(save_prefs(d))
   if path=='/api/reviews':
    with db() as c: result=save_reviews(c,d)
    safe_export();return self.send(result)
   if path=='/api/test-network': return self.send({'providers':test_network(str(d.get('proxy','')).strip())})
   if path=='/api/book-remove': return self.send(remove_book(d))
   if path=='/api/translation-kick':
    TRANSLATION_WAKE.set();return self.send({'ok':True})
   if path=='/api/book-edit':
    bid=d['id'];title=str(d['title']).strip()[:300];collection=str(d.get('collection','')).strip()[:100]
    if not title: raise ValueError('Title is required')
    with db() as c:
     if not c.execute('SELECT 1 FROM books WHERE id=?',(bid,)).fetchone(): raise ValueError('Book not found')
     if 'cover' in d:
      cover=d['cover']
      if cover is None:
       c.execute('DELETE FROM profile WHERE key IN (?,?)',('cover:'+bid,'cover-rev:'+bid))
      else:
       decode_cover(cover)
       c.execute('INSERT OR REPLACE INTO profile VALUES(?,?)',('cover:'+bid,cover))
       c.execute('INSERT OR REPLACE INTO profile VALUES(?,?)',('cover-rev:'+bid,hashlib.sha256(cover.encode()).hexdigest()[:16]))
     c.execute('UPDATE books SET title=?,collection=? WHERE id=?',(title,collection,bid))
    safe_export(); return self.send({'ok':True})
   if path=='/api/note': return self.send(save_note(d))
   if path=='/api/note-delete':
    with db() as c: c.execute('DELETE FROM notes WHERE id=?',(d['id'],))
    return self.send({'ok':True})
   if path=='/api/position': return self.send(save_position(d))
   if path=='/api/add': return self.send(add_word(d))
   if path=='/api/translate':
    with db() as c: r=dict(c.execute('SELECT * FROM words WHERE id=?',(d['id'],)).fetchone())
    if r['meaning']: return self.send(r)
    entry=local_entry(r['word'],r['source'],r['target'])
    meaning=entry.get('meaning') or translate(r['word'],r['source'],r['target'],d.get('engine','auto'),str(d.get('proxy','')).strip())
    if not meaning: raise ValueError('Empty translation')
    with LOCK:
     with db() as c: c.execute("UPDATE words SET meaning=?,ipa=CASE WHEN ipa='' THEN ? ELSE ipa END WHERE id=? AND meaning=''",(meaning,entry.get('ipa',''),r['id'])); r=dict(c.execute('SELECT * FROM words WHERE id=?',(r['id'],)).fetchone())
     safe_export()
    return self.send(r)
   if path=='/api/edit':
    with LOCK:
     with db() as c:
      old=c.execute('SELECT * FROM words WHERE id=?',(d['id'],)).fetchone()
      if not old:raise ValueError('Word not found')
      status=d.get('status',old['status'])
      if status not in ('new','learned'):raise ValueError('Invalid status')
      c.execute('UPDATE words SET meaning=?,status=? WHERE id=?',(str(d.get('meaning',old['meaning']))[:3000],status,d['id']));r=dict(c.execute('SELECT * FROM words WHERE id=?',(d['id'],)).fetchone())
     safe_export()
    return self.send(r)
   if path=='/api/delete':
    with LOCK:
     with db() as c: c.execute('DELETE FROM hits WHERE word_id=?',(d['id'],)); c.execute('DELETE FROM words WHERE id=?',(d['id'],)); c.execute('DELETE FROM review_events WHERE word_id=?',(d['id'],)); c.execute('DELETE FROM review_legacy WHERE word_id=?',(d['id'],))
     safe_export()
    return self.send({'ok':True})
   self.send({'error':'not found'},code=404)
  except Exception as e: self.send({'error':str(e)},code=400)
if __name__=='__main__':
 export_task()
 url='http://127.0.0.1:8765/'
 try: srv=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
 except OSError:
  try:
   with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url+'api/health',timeout=2) as response:
    if json.load(response).get('version')=='0.9.4':
     print('Reader already running. Opening '+url,flush=True); webbrowser.open(url); sys.exit(0)
  except Exception: pass
  print('Port 8765 is busy. Close the previous LINA Reader terminal and restart.',flush=True);sys.exit(1)
 print('LINA Reader 0.9.4: '+url+' — Keep this window open.',flush=True)
 if '--no-browser' not in sys.argv: threading.Timer(.3,lambda:webbrowser.open(url)).start()
 try: srv.serve_forever()
 except KeyboardInterrupt: pass
 finally: srv.server_close();export_task()
