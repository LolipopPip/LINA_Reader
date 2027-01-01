const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync('app/vocabulary-template.html','utf8');
class El {
 constructor(tag='div',text=''){this.tagName=tag.toUpperCase();this.textContent=text;this.children=[];this.value='';this.dataset={};this.style={setProperty(){}};this.classes=new Set();this.classList={add:c=>this.classes.add(c),remove:c=>this.classes.delete(c),contains:c=>this.classes.has(c)};this.listeners={}}
 set className(v){this.classes=new Set(v.split(' '))}get className(){return [...this.classes].join(' ')}
 append(...xs){for(let n of xs){if(n.fragment)this.children.push(...n.children);else this.children.push(n)}if(this.tagName==='SELECT'&&!this.value&&this.children.length)this.value=this.children[0].value}
 replaceChildren(...xs){this.children=[];this.textContent='';if(this.tagName==='SELECT')this.value='';this.append(...xs)}
 querySelectorAll(sel){let result=[];for(let n of this.children){if((sel==='button'&&n.tagName==='BUTTON')||(sel[0]==='.'&&n.classes.has(sel.slice(1))))result.push(n);result.push(...n.querySelectorAll(sel))}return result}
 addEventListener(k,fn){this.listeners[k]=fn}showModal(){this.open=true}close(){this.open=false;this.listeners.close?.()}click(){this.onclick?.()}
}
const ids=new Map(),storage=new Map(),timers=new Map(),requests=[];let timerId=0;
for(let m of html.matchAll(/<([a-z][a-z0-9]*)\b[^>]*\bid="([^"]+)"/g))ids.set(m[2],new El(m[1]));
const get=id=>ids.get(id);get('filter').value='all';get('color').value='all';
const entries=['alpha','beta','gamma','delta'].map((word,i)=>({id:word,word,meaning:'Meaning '+word,ipa:'',source:'en',target:'zh',added:'2027-01-01',count:1,status:'new'}));
let data={profile:'test-profile',epoch:'epoch',revision:1,words:entries,hits:entries.map((w,i)=>({word_id:w.id,book:'book',title:'Book',page:0,a:i,b:i+1,day:w.added,color:'yellow',context:w.word})),books:[{id:'book',title:'Book'}],stats:{},review_ids:[]};
get('data').textContent=JSON.stringify(data);
const ctx={document:{getElementById:get,createElement:t=>new El(t),createDocumentFragment:()=>Object.assign(new El(),{fragment:true})},window:{addEventListener(){}},location:{protocol:'http:',hostname:'127.0.0.1',pathname:'/vocabulary',origin:'http://127.0.0.1:8765',search:'',href:'http://127.0.0.1:8765/vocabulary'},localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},URL,URLSearchParams,Blob,crypto:require('crypto').webcrypto,navigator:{onLine:true,sendBeacon(){return true}},Option:class extends El{constructor(t,v){super('option',t);this.value=v}},fetch:async(path,opt)=>{let body=opt?.body?JSON.parse(opt.body):null;requests.push([path,body]);let result={ok:true};if(path==='/api/edit'){let w=data.words.find(x=>x.id===body.id);Object.assign(w,body);result={...w}}if(path==='/api/delete'){data.words=data.words.filter(w=>w.id!==body.id);data.hits=data.hits.filter(h=>h.word_id!==body.id)}if(path==='/api/reviews')result={stats:{},review_ids:body.events.map(e=>e.id)};return {ok:true,json:async()=>result}},setInterval(){},setTimeout:(f,ms)=>{let id=++timerId;timers.set(id,{f,ms});return id},clearTimeout:id=>timers.delete(id),scrollTo(){},alert:msg=>{throw Error(msg)},prompt:()=> 'Edited definition',confirm:()=>true,console};
vm.createContext(ctx);vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);const run=s=>vm.runInContext(s,ctx);
(async()=>{
 // Edit, status only and Delete are available on each word and use the same APIs as Reader.
 let card=get('list').querySelectorAll('.card')[0];let buttons=card.querySelectorAll('button');assert.deepEqual(buttons.map(b=>b.textContent),['Edit','Mastered','Delete']);
 await buttons[0].onclick();assert(requests.some(([p,b])=>p==='/api/edit'&&b.meaning==='Edited definition'));
 card=get('list').querySelectorAll('.card')[0];await card.querySelectorAll('button')[1].onclick();assert(requests.some(([p,b])=>p==='/api/edit'&&b.status==='learned'&&!('meaning' in b)));
 card=get('list').querySelectorAll('.card')[0];await card.querySelectorAll('button')[2].onclick();assert(requests.some(([p])=>p==='/api/delete'));assert.equal(get('list').querySelectorAll('.card').length,3);
 // The default can be changed in either direction, both grades use identical delay.
 assert.equal(get('autoDelay').value,'50');
 get('quiz').onclick();assert(get('modal').open);
 get('autoDelay').value='20';get('autoDelay').onchange();assert.equal(storage.get('lina-auto-delay:test-profile'),'20');
 let group=get('quizbody').querySelectorAll('.choices')[0],opts=group.querySelectorAll('button');let wrong=opts.find(b=>b.dataset.correct==='0'),right=opts.find(b=>b.dataset.correct==='1');wrong.onclick();assert(wrong.classList.contains('wrong'));assert(right.classList.contains('correct'));assert.equal(run('qi'),0);assert(opts.every(b=>b.disabled));
 let auto=[...timers.values()].find(t=>t.ms===20);assert(auto);auto.f();assert.equal(run('qi'),1);
 group=get('quizbody').querySelectorAll('.choices')[0];right=group.querySelectorAll('button').find(b=>b.dataset.correct==='1');right.onclick();assert(right.classList.contains('correct'));assert([...timers.values()].some(t=>t.ms===20));
 for(let delay of [5,50,100]){get('autoDelay').value=String(delay);get('autoDelay').onchange();assert([...timers.values()].some(t=>t.ms===delay));assert.equal(storage.get('lina-auto-delay:test-profile'),String(delay))}
 get('autoNext').checked=false;get('autoNext').onchange();assert(![...timers.values()].some(t=>[5,20,50,100].includes(t.ms)));get('quizbody').querySelectorAll('button').find(b=>b.textContent==='Next').onclick();assert.equal(run('qi'),2);
 get('close').onclick();assert(!get('modal').open);assert.equal(run('correct'),1);
 // Complete a real twenty-question round; all entries carry both the chosen and correct answer.
 const twenty=Array.from({length:20},(_,i)=>({id:'test'+i,word:'word'+i,source:'en',target:'zh',meaning:'meaning'+i,ipa:'',added:'2027-01-01',count:1,status:'new'}));
 ctx.twenty=twenty;run('entries=twenty;hits=[];reindex();filters();render()');
 get('autoNext').checked=true;get('autoDelay').value='100';get('quiz').onclick();
 for(let i=0;i<20;i++){
   let g=get('quizbody').querySelectorAll('.choices')[0];let chosen=g.querySelectorAll('button').find(b=>b.dataset.correct===(i%2===0?'1':'0'));assert(chosen);chosen.onclick();
   let next=[...timers.values()].find(t=>t.ms===100);assert(next);next.f();
 }
 assert(get('modal').open);assert(get('modal').classList.contains('summary-mode'));assert.equal(run('qi'),20);assert.equal(run('correct'),10);assert.equal(run('roundResults.length'),20);
 let rows=get('quizbody').querySelectorAll('.result-row');assert.equal(rows.length,20);
 for(let i=0;i<20;i++){let result=run('roundResults['+i+']');assert.equal(rows[i].children[0].textContent,result.word);assert.equal(rows[i].children[1].textContent,result.chosen);assert.equal(rows[i].children[2].textContent,result.meaning);assert.equal(rows[i].children[3].children[0].textContent,i%2===0?'Correct':'Incorrect');}
 assert.equal(get('quizbody').querySelectorAll('.summary-score')[0].textContent,'10 / 20 correct · 10 incorrect');
 get('quizbody').querySelectorAll('button').find(b=>b.textContent==='Back to vocabulary').onclick();assert(!get('modal').open);
 get('quiz').onclick();assert(!get('modal').classList.contains('summary-mode'));assert(!get('quizSettings').hidden);assert.equal(run('roundResults.length'),0);assert(!html.includes('Export review log'));
 console.log('PASS all four auto-next delays, identical correct/wrong timing, persisted preference, manual advance, full 20-entry result dialog, and round reset');
})().catch(e=>{console.error(e);process.exit(1)});
