/* LINA Reader: immutable source coordinates + reflowable visual pages. */
(function(root){
'use strict';
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
function build(pages){
 let parts=[],segments=[],length=0;
 for(let i=0;i<pages.length;i++){
  const text=String(pages[i].text||'');
  if(i){const sep='\n\n';parts.push(sep);length+=sep.length}
  segments.push({page:i,start:length,end:length+text.length,label:pages[i].label||'Text',text});
  parts.push(text);length+=text.length;
 }
 return {text:parts.join(''),segments};
}
function sourceAt(document,global){
 const segs=document.segments;if(!segs.length)return {page:0,offset:0};
 global=clamp(Math.trunc(global)||0,0,document.text.length);
 let lo=0,hi=segs.length-1;
 while(lo<hi){let m=Math.ceil((lo+hi)/2);if(segs[m].start<=global)lo=m;else hi=m-1}
 let s=segs[lo];return {page:s.page,offset:clamp(global-s.start,0,s.text.length)};
}
function globalAt(document,page,offset=0){
 let s=document.segments[clamp(Math.trunc(page)||0,0,Math.max(0,document.segments.length-1))];
 return s?s.start+clamp(Math.trunc(offset)||0,0,s.text.length):0;
}
function selections(document,a,b){
 a=clamp(a,0,document.text.length);b=clamp(b,a,document.text.length);
 let out=[];
 for(let i=sourceAt(document,a).page;i<document.segments.length;i++){
  let s=document.segments[i];if(s.start>=b)break;
  let x=Math.max(a,s.start)-s.start,y=Math.min(b,s.end)-s.start;
  while(x<y&&/\s/.test(s.text[x]))x++;while(y>x&&/\s/.test(s.text[y-1]))y--;
  if(x<y)out.push({page:s.page,a:x,b:y,context:s.text.slice(Math.max(0,x-140),Math.min(s.text.length,y+140)).trim()});
 }
 return out;
}
// Snap both selection endpoints to full lexical tokens using UTF-16 coordinates.
// Bound the scan to the selected span plus enough surrounding text for edge words.
function wordRanges(text,a,b,lang='en'){
 if(!Number.isFinite(a)||!Number.isFinite(b))return [];
 let lo=clamp(Math.min(a,b),0,text.length),hi=clamp(Math.max(a,b),0,text.length),click=lo===hi;
 const from=Math.max(0,lo-512),to=Math.min(text.length,hi+512),sample=text.slice(from,to),out=[];
 let tokens;
 if(/^(zh|ja|th|lo|km|my)(-|$)/i.test(lang)&&typeof Intl!=='undefined'&&Intl.Segmenter){
  tokens=Array.from(new Intl.Segmenter(lang,{granularity:'word'}).segment(sample)).filter(v=>v.isWordLike).map(v=>({i:v.index,t:v.segment}));
 }else tokens=Array.from(sample.matchAll(/[\p{L}\p{M}\p{N}]+(?:['’ʼ\u2010\u2011-][\p{L}\p{M}\p{N}]+)*/gu),m=>({i:m.index,t:m[0]}));
 for(let v of tokens){let x=from+v.i,y=x+v.t.length;if(v.t.length<=500&&(click?(x<=lo&&lo<=y):(x<hi&&y>lo)))out.push({a:x,b:y,word:v.t})}
 if(click){let exact=out.find(r=>r.a<=lo&&lo<r.b);return exact?[exact]:out.slice(-1)}return out;
}
function safeBoundary(text,n,direction){if(n>0&&n<text.length&&/[\uDC00-\uDFFF]/.test(text[n])&&/[\uD800-\uDBFF]/.test(text[n-1]))return n+direction;return n}
function endAt(text,start,fits,guess){
 const remaining=text.length-start;if(remaining<=0)return start;
 let hi=Math.max(1,Math.min(remaining,Math.ceil(guess*1.25))),lo=0;
 while(fits(start,start+hi)){lo=hi;if(hi===remaining)return text.length;hi=Math.min(remaining,hi*2)}
 while(hi-lo>1){let mid=Math.floor((lo+hi)/2);if(fits(start,start+mid))lo=mid;else hi=mid}
 let end=safeBoundary(text,start+Math.max(1,lo),-1);if(end<=start)end=safeBoundary(text,start+1,1);
 if(end<text.length&&!/\s/.test(text[end-1])&&!/\s/.test(text[end])){let p=end;while(p>start&&end-p<90&&!/\s/.test(text[p-1]))p--;if(p>start&&p-start>=Math.max(4,(end-start)*.6))end=p}
 return clamp(end,start+1,text.length);
}
function startAt(text,end,fits,guess){
 if(end<=0)return 0;let hi=Math.max(1,Math.min(end,Math.ceil(guess*1.25))),lo=0;
 while(fits(end-hi,end)){lo=hi;if(hi===end)return 0;hi=Math.min(end,hi*2)}
 while(hi-lo>1){let mid=Math.floor((lo+hi)/2);if(fits(end-mid,end))lo=mid;else hi=mid}
 let start=safeBoundary(text,end-Math.max(1,lo),1);if(start>=end)start=safeBoundary(text,end-1,-1);
 if(start>0&&!/\s/.test(text[start-1])&&!/\s/.test(text[start])){let p=start;while(p<end&&p-start<90&&!/\s/.test(text[p]))p++;if(p<end&&end-p>=Math.max(4,(end-start)*.6))start=p}
 return clamp(start,0,end-1);
}
function paginator(text,fits,initial,guess=1600){
 let size=Math.max(1,guess),anchor=clamp(safeBoundary(text,Math.trunc(initial)||0,-1),0,Math.max(0,text.length-1)),pages=[];
 if(text.length){let end=endAt(text,anchor,fits,size);pages.push({start:anchor,end});size=Math.max(1,end-anchor)}
 else pages.push({start:0,end:0});
 const obj={pages,anchor,append(){let start=pages.at(-1).end;if(start>=text.length)return null;let end=endAt(text,start,fits,size);let p={start,end};pages.push(p);size=.7*size+.3*(end-start);return p},prepend(){let end=pages[0].start;if(end<=0)return null;let start=startAt(text,end,fits,size);let p={start,end};pages.unshift(p);size=.7*size+.3*(end-start);return p},get complete(){return pages[0].start===0&&pages.at(-1).end===text.length},estimate(){let avg=Math.max(1,size),left=Math.ceil(pages[0].start/avg),right=Math.ceil((text.length-pages.at(-1).end)/avg);return {left,right,total:pages.length+left+right}},indexAt(pos){let lo=0,hi=pages.length-1;while(lo<hi){let m=Math.ceil((lo+hi)/2);if(pages[m].start<=pos)lo=m;else hi=m-1}return lo}};
 return obj;
}
root.LinaPagination={build,sourceAt,globalAt,selections,wordRanges,paginator,endAt,startAt};
})(typeof module==='object'&&module.exports?module.exports:window);
