"""Optional: redraw the README's clean demonstration illustrations (Pillow)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import re
from make_examples import CHAPTERS
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/images';OUT.mkdir(exist_ok=True)
# Illustrations do not use screenshots or personal reading data.
SANS='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
SB='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
SERIF='/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'
SEB='/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
CJK='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
ink='#292b2d';gray='#717377';line='#c9cacc';panel='#f8f8f7';white='#ffffff';dark='#555759'
palette={'tranquil':'#f4dd8a','luminous':'#d8b4c8','resilient':'#a7c4de','deliberate':'#d1bee2'}
def f(n,style='sans'):
 return ImageFont.truetype({'sans':SANS,'bold':SB,'serif':SERIF,'serifbold':SEB,'cjk':CJK}[style],n)
def txt(d,xy,t,n=20,col=ink,style='sans',anchor=None):
 d.text(xy,t,font=f(n,style),fill=col,anchor=anchor)
def rounded(d,rect,fill=white,outline=line,rad=9,width=1):
 d.rounded_rectangle(rect,radius=rad,fill=fill,outline=outline,width=width)
def button(d,x,y,t,w=None,primary=False,size=17,h=40):
 font=f(size);w=w or int(d.textlength(t,font=font))+30
 rounded(d,(x,y,x+w,y+h),dark if primary else '#fafafa',dark if primary else line,7)
 txt(d,(x+w/2,y+h/2),t,size,white if primary else ink,anchor='mm')
 return x+w
def wrap(d,text,x,y,maxw,fontsize=25,step=40,highlights=None,col=ink):
 font=f(fontsize,'serif');cx=x
 for token in re.findall(r'\S+\s*',text):
  w=d.textlength(token,font=font)
  if cx+w>x+maxw:cx=x;y+=step
  core=re.sub(r'[^a-zA-Z]+$','',token.strip()).lower()
  if highlights and core in highlights:
   ww=d.textlength(token.strip(),font=font);rounded(d,(cx-1,y+2,cx+ww+2,y+fontsize+8),highlights[core],None,3)
  d.text((cx,y),token,font=font,fill=col);cx+=w
 return y+step
def texture(size):
 im=ImageOps.fit(Image.open(ROOT/'app/stone.webp').convert('RGB'),size)
 return Image.blend(im,Image.new('RGB',size,'#d1d2d4'),.22)
def reader():
 im=texture((1440,880));d=ImageDraw.Draw(im)
 d.rectangle((0,0,1440,70),fill='#f3f3f3')
 txt(d,(28,20),'LINA Reader',28,style='serifbold')
 x=260
 for t,primary,w in [('Bookshelf',False,118),('+ Import',True,107),('+ Dictionary',False,141)]:
  x=button(d,x,14,t,w,primary)+10
 for j,c in enumerate(['#f4dd8a','#d8b4c8','#a7c4de','#d1bee2','#e5b591','#b9bdc2']):
  rounded(d,(x+j*32,24,x+j*32+26,50),c,'#a0a1a1',5,1)
 button(d,x+202,14,'+ Note',86)
 button(d,1215,14,'Focus',80);button(d,1304,14,'Aa Settings',117)
 # reading paper and quiet side panel
 rounded(d,(28,89,974,824),'#fbfbfa','#d1d1d0',12)
 rounded(d,(997,89,1412,850),'#f7f7f7','#bfc0c2',11)
 txt(d,(58,116),'PDF page 1',16,gray)
 txt(d,(76,163),'The quiet morning',33,style='serifbold')
 y=225
 for para in CHAPTERS[0][1][:3]:
  y=wrap(d,para,76,y,840,24,38,palette)+25
 txt(d,(66,790),'‹',46,'#a2a4a7',anchor='mm');txt(d,(935,790),'›',46,'#a2a4a7',anchor='mm')
 button(d,395,837,'1 / 4',100,h=32,size=15);button(d,506,837,'Single page',145,h=32,size=15)
 txt(d,(1021,111),'Vocabulary',29,style='serifbold')
 txt(d,(1237,116),'Notes',24,gray,'serifbold')
 d.line((1020,154,1388,154),fill=line,width=2)
 button(d,1020,167,'English  ⌄',154);txt(d,(1195,185),'→',20,anchor='mm');button(d,1216,167,'Chinese  ⌄',172)
 button(d,1020,219,'All books  ⌄',180);button(d,1210,219,'All colors  ⌄',178)
 rounded(d,(1020,272,1388,312),white,line,6);txt(d,(1033,283),'Search vocabulary',16,gray)
 entries=[('tranquil','宁静的','#f4dd8a','Yellow'),('luminous','明亮的；发光的','#d8b4c8','Pink'),('resilient','有韧性的','#a7c4de','Blue')]
 y=329
 txt(d,(1022,y),'2027-01-01',15,gray);y+=26
 for word,meaning,c,name in entries:
  rounded(d,(1020,y,1388,y+130),white,'#c7c9ca',8)
  txt(d,(1040,y+12),word,25,style='serifbold')
  txt(d,(1040,y+47),meaning,20,style='cjk')
  rounded(d,(1040,y+83,1129,y+109),'#f4f4f4',None,12)
  d.ellipse((1048,y+89,1062,y+103),fill=c,outline='#a6a6a6');txt(d,(1069,y+85),name,13)
  for x,t in [(1143,'Edit'),(1207,'Mastered'),(1310,'Delete')]:button(d,x,y+81,t,63 if t!='Mastered' else 94,size=12,h=29)
  y+=141
 button(d,1020,799,'Open vocabulary',193,True,16);button(d,1223,799,'Download HTML',165,False,15)
 im.save(OUT/'reader-overview.png',optimize=True)
def features():
 im=Image.new('RGB',(1440,780),'#e9e9e9');d=ImageDraw.Draw(im)
 # Panels on simple gray canvas; reproduces actual labels in v0.9.4.
 for r in [(35,30,700,750),(730,30,1405,750)]:rounded(d,r,'#fafafa','#d1d2d3',18)
 txt(d,(76,61),'Offline dictionary',35,style='serifbold')
 button(d,76,128,'English  ⌄',254,h=57,size=22);txt(d,(356,158),'→',24,anchor='mm');button(d,384,128,'Chinese  ⌄',275,h=57,size=22)
 txt(d,(76,211),'3,630 built-in (YAYA) · 5 imported',21,gray)
 txt(d,(76,265),'JSON, CSV, TSV, TXT, YAYA/LINA HTML',19,gray)
 txt(d,(76,304),'word, meaning, ipa (optional)',19,gray)
 rounded(d,(76,364,659,476),'#f1f1f1','#d2d3d4',10)
 txt(d,(98,383),'dictionary-sample.csv',22,style='bold')
 txt(d,(98,426),'5 entries imported · 5 new · 0 updated',18,gray)
 button(d,422,507,'Done',90,h=49,size=20);button(d,524,507,'Choose file',135,True,h=49,size=18)
 txt(d,(76,650),'Local lookup • No Internet required',20,gray)
 txt(d,(773,61),'1 / 20',21,gray)
 txt(d,(773,113),'tranquil',41,style='serifbold')
 options=[('宁静的','#dcead9','#9fb79b'),('明亮的；发光的','#f2dada','#cb9e9f'),('有韧性的','#ffffff',line),('有意的','#ffffff',line)]
 y=183
 for t,fill,edge in options:
  rounded(d,(773,y,1362,y+70),fill,edge,9,2)
  txt(d,(799,y+19),t,25,style='cjk');y+=83
 txt(d,(773,532),'Wrong',22,gray)
 button(d,773,583,'Next',102,True,size=21,h=50)
 txt(d,(773,681),'Auto advance',19,gray);button(d,1005,657,'50 ms  ⌄',165,size=18,h=49)
 txt(d,(1375,68),'×',27,gray,anchor='mm')
 im.save(OUT/'dictionary-review.png',optimize=True)
def cover():
 im=Image.new('RGB',(500,760),'#e6e5df');d=ImageDraw.Draw(im)
 d.rectangle((25,25,475,735),outline='#777970',width=2)
 # original garden house line-art
 c='#797d75'
 d.polygon([(85,410),(250,275),(415,410)],outline=c,width=4)
 d.rectangle((85,410,415,585),outline=c,width=4)
 for xx in (140,195,250,305,360):d.line((xx,410,xx,585),fill=c,width=2)
 d.line((85,465,415,465),fill=c,width=2);d.line((85,525,415,525),fill=c,width=2)
 d.rectangle((221,465,279,585),outline=c,width=3)
 d.ellipse((216,233,284,301),outline='#aba18a',width=3)
 for i in range(4):
  x=106+i*75;d.line((x,585,x-2,635),fill=c,width=2);d.ellipse((x-21,597,x,618),outline=c,width=2);d.ellipse((x,611,x+20,632),outline=c,width=2)
 txt(d,(250,98),'The Glasshouse',37,style='serifbold',anchor='mm')
 txt(d,(250,148),'at Dawn',40,style='serifbold',anchor='mm')
 txt(d,(250,684),'LINA READER',18,gray,'bold','mm')
 im.save(ROOT/'examples'/'The Glasshouse at Dawn - cover.png',optimize=True)
def storage():
 im=Image.new('RGB',(1440,520),'#f3f3f3');d=ImageDraw.Draw(im)
 rounded(d,(40,60,436,460),white,line,16)
 rounded(d,(500,60,1400,460),white,line,16)
 icon=Image.open(OUT/'icon.png').convert('RGBA');icon.thumbnail((100,100));im.paste(icon,(68,87),icon)
 txt(d,(190,96),'LINA.exe',32,style='serifbold')
 txt(d,(190,145),'Program',20,gray)
 txt(d,(68,223),'%LOCALAPPDATA%',22,style='bold')
 txt(d,(68,263),'Programs\\LINA Reader',21)
 txt(d,(68,346),'Replace when updating',21,gray)
 # line from exe to data, not merging
 d.line((437,260,494,260),fill='#77797a',width=3);d.polygon([(492,250),(503,260),(492,270)],fill='#77797a')
 txt(d,(548,91),'Your library stays separate',30,style='serifbold')
 txt(d,(548,146),'%LOCALAPPDATA%\\LINA Reader',22,gray)
 d.line((548,197,1354,197),fill=line,width=2)
 for y,title,detail in [(225,'Library/','Imported original books'),(293,'data/reader.sqlite3','Vocabulary, notes, covers, progress, custom dictionaries'),(361,'data/Vocabulary.html','Generated vocabulary view')]:
  rounded(d,(548,y,583,y+32),'#dedfdf',None,5);d.line((555,y+10,576,y+10),fill='#818385',width=2)
  txt(d,(602,y-2),title,21,style='bold');txt(d,(602,y+29),detail,18,gray)
 im.save(OUT/'storage.png',optimize=True)
if __name__=='__main__':
 reader();features();cover();storage()
