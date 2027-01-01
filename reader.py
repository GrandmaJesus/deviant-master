"""Turn an OBS recording of the deviant storage screen into a list of deviants. Everything runs locally."""
import cv2, numpy as np, os, re, csv, sys, json, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from rapidfuzz import fuzz
import detect as D
HERE=os.path.dirname(os.path.abspath(__file__))
FPS=20; SOLID=150
BOX=[(24,254),(291,254),(24,312),(291,312),(24,370),(291,370)]   # trait boxes, from popup left / rating label top
TX0,TX1=52,212                                                   # text window inside a trait box

def tint(c):
    b,g,r=[float(c[...,i].mean()) for i in range(3)]
    return 'gold' if r-b>16 else 'green' if g-r>16 else None

def crops(f,x,y):
    x1=x+560
    if x<0 or y<128 or x1>D.W or y+170>D.H: return None
    d={'head':f[y-124:y-22,x+12:x+405],'tag':f[y-84:y-50,x+430:x+555],
       'skill':f[y-6:y+38,x+470:x+552],'act':f[y+66:y+110,x+470:x+552],'fus':f[y+138:y+182,x+300:x+552]}
    for i,(bx,by) in enumerate(BOX):
        c=f[y+by:y+by+42,x+bx:x+bx+230]
        if c.shape!=(42,230,3) or not tint(c[4:38,44:50]): break
        d[f't{i}']=c
    return d

def scan_part(a):
    path,t0,t1=a; cv2.setNumThreads(2); cap=cv2.VideoCapture(path); rate=cap.get(cv2.CAP_PROP_FPS) or 60
    step=max(1,round(rate/FPS)); i=int(round(t0*rate)); i+=(-i)%step; cap.set(cv2.CAP_PROP_POS_FRAMES,i); end=t1*rate; out=[]
    while i<end:
        if not cap.grab(): break
        if i%step==0:
            f=D.normalise(cap.retrieve()[1]); g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY); shop=D.shelves(g); r={'t':i/rate,'slot':None if shop else D.slot(f)}
            r['bar']=D.bar_profile(f); p=D.popup(g)
            if int(r['t']*FPS)%4==0: r['links']=D.links(g)
            if p and p[3]>=100:
                c=crops(f,p[0],p[1])
                if c: r.update(p=p,c={k:cv2.imencode('.png',v,[16,1])[1] for k,v in c.items()})
            if shop:
                r['shop']=True
                if not p and int(r['t']*FPS)%5==0: r['sign']=[cv2.imencode('.png',f[z],[16,1])[1] for z in(D.TITLE,D.STOCK)]; r['list']=cv2.imencode('.jpg',cv2.resize(g,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA),[1,90])[1]
            if not r['slot']:                                     # not a square of the large storage: any other list on screen
                o=D.shelf_row(f) if shop else D.outline(f,p)
                if o:
                    r['out']=o; r['chain']=not shop and D.chained(g,o)
                    if not p: r['pan']=cv2.imencode('.jpg',cv2.resize(g,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA),[1,90])[1]
            if not p: r['count']=cv2.imencode('.png',f[370:414,1850:1975],[16,1])[1] if int(r['t']*FPS)%10==0 else None
            out.append(r)
        i+=1
    return out

def frames(path,progress):
    cap=cv2.VideoCapture(path); dur=cap.get(cv2.CAP_PROP_FRAME_COUNT)/(cap.get(cv2.CAP_PROP_FPS) or 60); cap.release()
    if dur<=0: raise ValueError('This file could not be opened as a video.')
    n=max(1,min(6,(os.cpu_count() or 4)//2)); size=max(4.0,min(15.0,dur/n)); k=int(np.ceil(dur/size)); out=[]
    with ProcessPoolExecutor(n) as ex:
        for j,r in enumerate(ex.map(scan_part,[(path,a*size,min(dur+1,(a+1)*size)) for a in range(k)])):
            out+=r; progress(.75*(j+1)/k,'Watching the recording')
    return out

# ---------- text ----------
_ocr=None
def ocr(img,scale=1.0):
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr=RapidOCR(intra_op_num_threads=8)
    r,_=_ocr(img,use_det=False,use_cls=False)
    return (r[0][0].strip(),float(r[0][1])) if r else ('',0.0)

def dec(b): return cv2.imdecode(b,1)

def stitch(cs):
    """Join frames of a scrolling name. -> (strip from the first letter on, does it scroll)"""
    g=[cv2.cvtColor(c,cv2.COLOR_BGR2GRAY)[3:39,TX0:TX1].astype(np.float32) for c in cs]
    w=TX1-TX0; pos=[0]; base=g[0]
    for k in range(1,len(g)):
        best=(-2,0)
        for d in range(-1,6):                                     # about 1.5 px per frame at 20 fps
            s=pos[-1]+d-pos[-1]
            a=g[k-1][:,max(0,s)+6:w-6+min(0,s)]; b=g[k][:,6-min(0,s):w-6-max(0,s)]
            a0=a-a.mean(); b0=b-b.mean(); q=float((a0*b0).sum()/(np.sqrt((a0**2).sum()*(b0**2).sum())+1e-6))
            if q>best[0]+1e-4: best=(q,d)
        pos.append(pos[-1]+best[1])
    if len(pos)>4:                                                # steady speed: straight line through the shifts
        v=np.polyfit(range(len(pos)),pos,1)[0]; moving=v>.6
    else: moving=pos[-1]>2; v=pos[-1]/max(1,len(pos)-1)
    if not moving: return np.median(np.stack(g[-9:]),0).astype(np.uint8),False
    pos=[max(0,p) for p in pos]; strip=np.zeros((36,max(pos)+w),np.float32); strip[:,:w]=g[0]; edge=w-3
    for c,p in zip(g,pos):
        if p+w-3>edge: strip[:,edge:p+w-3]=c[:,edge-p:w-3]; edge=p+w-3
        # refresh the already seen part with solid frames, away from the clipped edges
        strip[:,p+6:p+w-6]=np.maximum(strip[:,p+6:p+w-6]*.0,c[:,6:w-6])
    return strip[:,:edge].astype(np.uint8),True

def ink(strip):
    bg=np.percentile(strip,10); m=(strip>max(110,bg+50)).sum(0)>=2
    return m

def first_name(strip,moving):
    """Cut the strip after the first complete name. -> (image, end was seen, last letter complete)"""
    m=ink(strip); xs=np.where(m)[0]
    if len(xs)==0: return strip,False,False
    run=0
    for x in range(xs[0],len(m)):
        run=0 if m[x] else run+1
        if run>=17 and x-run-xs[0]>25: return strip[:,:x-run+9],True,True
    tail=len(m)-1-xs[-1]
    if not moving: return strip,bool(tail>=17),bool(tail>=3)                  # must stop clear of the clipped edge
    w=1
    while w<=xs[-1] and m[xs[-1]-w]: w+=1
    return strip,False,bool(tail>=3 or w>=11)                     # a digit is 12-13 px wide, so 11 means it is all there

def norm(s): return re.sub(r'[^a-z0-9]','',s.lower().replace('–','-'))
def load_known():
    T=list(csv.DictReader(open(os.path.join(HERE,'known_traits.csv'),encoding='utf-8-sig')))
    S=[r['species'] for r in csv.DictReader(open(os.path.join(HERE,'known_species.csv'),encoding='utf-8-sig'))]
    C={}
    for r in T:
        names=[r['trait']]+[a.strip() for a in r['aliases'].split(';') if a.strip()]
        lv=int(r['highest_level_known'] or 0)
        if r['category']=='Variant':
            who=re.sub(r'\(.*?\)','',r['effect_or_variant']); al=re.findall(r'\((.*?)\)',r['effect_or_variant'])
            many='Many species' in who
            for w in (S if many else [w.strip().split(' - ')[0] for w in who.split(',')])+al:
                C.setdefault(norm(w+r['trait']),(f'{w} – {r["trait"]}',0,'Variant'))
        for n in names: C.setdefault(norm(n),(r['trait'],lv,r['category']))
    return C,S
KNOWN,SPECIES=load_known()
ROWS=list(csv.DictReader(open(os.path.join(HERE,'known_traits.csv'),encoding='utf-8-sig')))
NO_NUMBER={r['trait']:r['if_no_number_and_end_seen'] for r in ROWS}
SP={norm(s):s for s in SPECIES}; SP['gentlemanrabbit']='Gentleman Rabbit'; NICK={}; SP['employeenoh37']='Employee No. H37'
RENAMED={'Azure Dragon':'Chefosaurus Rex'}; SP.update({norm(a):b for a,b in RENAMED.items()})   # the game shows a new name for the same deviant
VAR={norm(r['trait']):r['trait'] for r in csv.DictReader(open(os.path.join(HERE,'known_traits.csv'),encoding='utf-8-sig')) if r['category']=='Variant'}

TRAITOF={m.group(1):r['trait'] for r in ROWS if r['category']=='Variant' and (m:=re.match(r'[^,(]+ - ([^,(]+?)\s*(?:\(.*)?$',r['effect_or_variant']))}   # Nutcracker - Displaced Fairy Tale has the Twisted Fairy Tale trait
def as_trait(who):
    """The deviant's name with its version called what its trait calls it."""
    b,s,v=who.partition(' – '); return b+s+TRAITOF.get(v,v)

def match_trait(text,end,who=''):
    """-> name, level, score 0-100, runner-up, category"""
    who=as_trait(who)
    m=re.match(r'^(.*?)[\s\-–]*(\d)$',text) if text else None
    body,dig=(m.group(1),m.group(2)) if m and norm(text) not in KNOWN else (text,None)
    q=norm(body); res=[]
    base,_,var=who.partition(' – '); own={norm(who):(who,0,'Variant')} if var else {}
    for k,(n,lv,cat) in {**KNOWN,**own}.items():
        if cat=='Variant' and ' – ' in n and n!=who and var and norm(n).startswith(norm(base)): continue
        if end: s=fuzz.ratio(q,k)
        else: s=max(fuzz.ratio(q,k[:len(q)+d]) for d in (-1,0,1)) if len(k)>=len(q)-1 else fuzz.ratio(q,k)-8
        res.append((s,n,lv,cat,k))
    res.sort(key=lambda r:-r[0]); b=res[0]; alt=next((r for r in res if r[1]!=b[1]),None)
    return b,dig,alt

ICON=cv2.imread(os.path.join(HERE,'templates','icon_scp.png'),0)
def is_scp(c):
    g=cv2.cvtColor(c,cv2.COLOR_BGR2GRAY)[:, :44]; return float(cv2.matchTemplate(g,ICON,cv2.TM_CCOEFF_NORMED).max())>.8

def read_trait(cs,who=''):
    who=as_trait(who)
    solid=cs[-1]; strip,moving=stitch(cs); img,end,whole=first_name(strip,moving)
    img=cv2.copyMakeBorder(img,6,6,8,12,cv2.BORDER_REPLICATE); text,conf=ocr(cv2.cvtColor(img,cv2.COLOR_GRAY2BGR))
    text=text.replace('—','–'); r={'raw':text,'end_seen':end,'color':tint(solid[4:38,44:50]),'flags':[]}
    b,dig,alt=match_trait(text,end,who)
    if (is_scp(solid) and norm(b[1]) not in('chaos',) and 'Infrasonic' not in b[1]) or b[3].startswith('Ignored') and b[0]>85:
        r.update(name=text,skipped=True); return r
    if dig and not b[2]:
        b2,_,alt2=match_trait(text+'~',end,who)                   # the digit belongs to the name
        if b2[0]>=b[0]-3: b,alt,dig=b2,alt2,None
    score,name,lv,cat,_=b
    if alt and alt[1].startswith(name+' – '):                     # a Prism trait only comes on a deviant named Prism
        av=alt[1].partition(' – ')[2]
        if 'Purple' not in av and who and not who.endswith(' – '+av): alt=None
    if name==who: alt=None                                        # the deviant's own name already says it
    if score<78 or conf<.5: r['flags'].append('unknown trait'); r.update(name=text or '?',level='X' if not end else (dig or '')); return r
    if alt and score-alt[0]<4 and not(alt[1].endswith(name) or name.endswith(alt[1])) and not((end or dig) and alt[1].startswith(name+' – ')): r['flags'].append(f'could also be {alt[1]}')
    elif score<88: r['flags'].append('name unclear')
    if dig and (end or whole): level=dig
    elif end: level=NO_NUMBER.get(name,'X') if lv else ''         # Worn-out hides its 1, Cheer Up and Feeling Blue show it
    else: level='X' if lv else ''
    if level.isdigit() and int(level)>max(lv,1): r['flags'].append('unexpected level')
    r.update(name=name,level=level); return r

def glyph(c):
    """The rightmost number in a value box, cut tight and centred on a fixed canvas."""
    g=c.max(2).astype(np.float32); g-=np.percentile(g,20); g=np.clip(g,0,None); m=(g>60)
    xs=np.where(m[8:36].sum(0)>=2)[0]
    if not len(xs): return None,0
    n=1; a=xs[-1]
    for x in xs[::-1]:
        if a-x>4: break
        a=x
    ys=np.where(m[:,a:xs[-1]+1].any(1))[0]; w=xs[-1]-a+1; h=ys[-1]-ys[0]+1
    if w>24 or h>32 or h<12: return None,xs[-1]-xs[0]+1
    k=np.zeros((36,28),np.float32); t=g[ys[0]:ys[-1]+1,a:xs[-1]+1]; k[(36-h)//2:(36-h)//2+h,(28-w)//2:(28-w)//2+w]=t/max(1,t.max())
    return k,xs[-1]-xs[0]+1

DIG=np.load(os.path.join(HERE,'templates','digits.npz')) if os.path.exists(os.path.join(HERE,'templates','digits.npz')) else {}
def which(k):
    b=cv2.GaussianBlur(k,(3,3),0); r=[]
    for d in DIG:
        t=cv2.GaussianBlur(DIG[d],(3,3),0); big=cv2.copyMakeBorder(b,2,2,2,2,cv2.BORDER_CONSTANT)
        r.append((float(cv2.matchTemplate(big,t,cv2.TM_CCOEFF_NORMED).max()),d))
    r.sort(reverse=True); return r[0][1] if r and r[0][0]>.8 and r[0][0]-r[1][0]>.05 else ''

def vote(out):
    v=max(set(out),key=out.count); return v,v!='' and out.count(v)*3>=len(out)*2

def digit(cs):
    out=[]
    for c in cs: k,_=glyph(c); out.append(which(k) if k is not None else '')
    return vote(out)

def fusion(cs):
    out=[]
    for c in cs:
        k,span=glyph(c)
        if k is not None and span<30: out.append(which(k)); continue
        q=ocr(c)[0].lower(); out.append('Cannot be fused' if re.search(r'fus|sed|annot|cann|nnot|not b|can|be f',q) else '')
    return vote(out)

def species(c):
    g=cv2.cvtColor(c,cv2.COLOR_BGR2GRAY); light=np.median(g[:, :12],1)>120; top=len(light)-4
    while top>0 and light[top-1]: top-=1                          # header block, measured up from its foot
    top=top if top<len(light)-50 else 40; h=c[top:]; two=h.shape[0]>80
    h=np.clip((h.astype(np.float32)-25)*2.6,0,255).astype(np.uint8)   # keeps the near-black name, whitens faint text behind it
    parts=[h[16:52],h[52:90]] if two else [h[14:56]]
    t=' '.join(ocr(p)[0] for p in parts).replace('－','-').strip(); t=re.sub(r'\s*[-–—]\s*',' – ',t,count=1) if re.search(r'\s[-–—]|[-–—]\s',t) else t
    base,_,var=t.partition(' – ')
    if two and not var:
        a,b=[ocr(p)[0].strip(' -–—') for p in parts]; k=max([*VAR,*map(norm,TRAITOF)],key=lambda s:fuzz.ratio(norm(b),s))
        if fuzz.ratio(norm(b),k)>=86: base,var=a,b
    if NICK:                                                      # a deviant the player gave a name of their own
        k=max(NICK,key=lambda s:fuzz.ratio(norm(base),s))
        if fuzz.ratio(norm(base),k)>=90: return NICK[k],True,t
    k=max(SP,key=lambda s:fuzz.ratio(norm(base),s)); s=fuzz.ratio(norm(base),k); name=SP[k] if s>=80 else base; ok=s>=86
    if var:
        V={**VAR,**{norm(x):x for x in TRAITOF}}; v=max(V,key=lambda s:fuzz.ratio(norm(var),s)); sv=fuzz.ratio(norm(var),v); name+=' – '+(V[v] if sv>=80 else var); ok&=sv>=86
    return name,ok,t

def kind(c):
    b,g,r=[float(np.median(c[2:12,60:120,i])) for i in range(3)]
    return 'Combat' if r>g+40 and b>g else 'Crafting' if b>r+40 else 'Territory' if r>b+40 else '?'

def fill_slots(fr):
    last=None; i=0
    while i<len(fr):
        r=fr[i]
        if 'c' not in r:
            if r['slot']: last=r
            i+=1; continue
        j=i
        while j+1<len(fr) and 'c' in fr[j+1] and fr[j+1]['t']-fr[j]['t']<.12 and abs(fr[j+1]['p'][0]-fr[j]['p'][0])+abs(fr[j+1]['p'][1]-fr[j]['p'][1])<60: j+=1
        if not any(x['slot'] or x.get('out') for x in fr[i:j+1]) and not any(x.get('out') for x in fr[max(0,i-7):i] if last and x['t']>last['t']) and last and r['t']-last['t']<.35:
            for x in fr[i:j+1]: x['slot']=last['slot']; x['guess']=True
        lit=[x for x in fr[i:j+1] if x['slot']]
        if lit:                                                   # the popup hides its own slot in some frames
            now=lit[0]['slot']
            for x in fr[i:j+1]:
                if x['slot']: now=x['slot']
                else: x['slot']=now
            last=lit[-1]
        i=j+1
    return fr

def segments(fr):
    seg=[]; cur=None
    for r in fr:
        if 'c' in r and r['slot']:
            s=r['slot']
            if cur and cur[-1]['slot'][0]==s[0] and abs(cur[-1]['slot'][1]-s[1])<4 and r['t']-cur[-1]['t']<.12: cur.append(r)
            else: cur=[r]; seg.append(cur)
        elif 'c' in r and cur and r['t']-cur[-1]['t']<.12: pass
    return seg

def where(s,o,V):
    """-> (kind of place, its name, item count, number of the machine)"""
    t=s[len(s)//2]['t']; v=next((v for v in V if v['start']-.3<=t<=v['end']+.3),None); k=D.place(o,v)
    return (k,v['name'],v['count'],v['no']) if k=='shop' else (k,'',None,0)

def outside(fr):
    """Looks at deviants that are not in the large storage: the character's side of the screen, or any other menu. -> [(frames, outline, small picture, linked, place)]"""
    out=[]; i=0
    while i<len(fr):
        if 'c' not in fr[i] or fr[i]['slot']: i+=1; continue
        j=i
        while j+1<len(fr) and 'c' in fr[j+1] and not fr[j+1]['slot'] and fr[j+1]['t']-fr[j]['t']<.12: j+=1
        k=i
        while k>0 and 'c' not in fr[k-1] and not fr[k-1]['slot'] and fr[i]['t']-fr[k-1]['t']<.6: k-=1
        o=None; part=[]
        for x in fr[i:j+1]:                                       # another square without the popup going away in between
            if x.get('out'):
                if o and max(abs(x['out'][0]-o[0]),abs(x['out'][1]-o[1]))>24 and len(part)>1: out.append((part,o,k)); part=[]; k=i
                o=x['out']
            part.append(x)
        out.append((part,o,k)); i=j+1
    r=[]; V=machines(fr)
    for s,o,k in out:
        pre=[x for x in fr[k:k+14] if x['t']<s[0]['t'] and x.get('out')]
        if not o and pre: o=pre[-1]['out']
        mine=[x for x in pre if o and max(abs(x['out'][0]-o[0]),abs(x['out'][1]-o[1]))<9]; pan=next((x['pan'] for x in reversed(mine) if 'pan' in x),None)
        r.append((s,o,pan,any(x.get('chain') for x in mine+[x for x in s if x.get('out')]),where(s,o,V)))
    return [x for x in r if len(x[0])>=3 and max(f['p'][3] for f in x[0])>=SOLID]

def machines(fr):
    """Every time a vending machine was open: [dict(start, end, name, count, view)], with no the number of the machine it was.
    It is the same machine as before, unless its name, its item count or the top of its list shows that it is another one."""
    V=[]; gone=99
    for r in fr:
        if r.get('shop'):
            if gone>FPS*.3: V.append(dict(start=r['t'],signs=[],views=[]))
            V[-1]['end']=r['t']; gone=0
            if 'sign' in r: V[-1]['signs'].append(r['sign']); V[-1]['views'].append(r['list'])
        elif 'p' not in r: gone+=1
    known=[]
    for v in V:
        L=v.pop('signs'); w=v.pop('views'); L=[L[i] for i in sorted({len(L)*k//5 for k in range(5)})] if L else []; names=[]; counts=[]
        for a,b in L:
            t,c=ocr(dec(a)); names.append(t if c>.8 else ''); m=re.search(r'(\d{1,3})\s*/\s*\d{2,3}',ocr(dec(b))[0]); counts.append(int(m.group(1)) if m else None)
        v.update(sign(max(set(names),key=names.count) if names else '',max(set(counts),key=counts.count) if counts else None)); v['view']=[cv2.imdecode(x,0) for x in w[:3]]
        v['no']=next((k for k,o in enumerate(known) if o['name']==v['name'] and (None in(o['count'],v['count']) or o['count']==v['count']) and (not o['view'] or not v['view'] or any(D.alike(x,y) for x in o['view'] for y in v['view']))),None)
        if v['no'] is None: v['no']=len(known); known.append(v)
    return V

def sign(title,count):
    """The usual title only says Shelves, so anything else there is the machine's own name."""
    t=title.strip(' .|-'); return dict(name='' if len(norm(t))<2 or fuzz.ratio(norm(t),'shelves')>=65 else t[:40],count=count)

def linked_slots(fr,known):
    """Slots that show the chain. Every square in view is checked, because the popup often hides the corner of its own."""
    n={}
    for r in fr:
        if not r.get('links') or not r['slot'] or r.get('guess'): continue
        y=r['slot'][1]
        if r['t'] not in known: continue                          # between two looks the row is not certain
        scroll=known[r['t']]+known[r['t'],'y']-y
        for c,t in r['links']:
            k=round((t-y)/D.PITCH)
            if abs(t-y-k*D.PITCH)<6: s=(int(round((y-D.GY+scroll)/D.PITCH))+k)*D.COLS+c+1; n[s]=n.get(s,0)+1
    return {s for s,k in n.items() if k>1}

def total_count(fr):
    v=[]
    for r in fr:
        if r.get('count') is not None:
            m=re.search(r'(\d{1,3})\s*/\s*(\d{3})',ocr(dec(r['count']))[0])
            if m: v.append(int(m.group(1)))
    return max(set(v),key=v.count) if v else 0

def use_variant(species_name,tr):
    """A variant's name says which trait it has: The Digby Boy – Prism with "Voluntary Overtime..." has the Prism one."""
    var=as_trait(species_name).partition(' – ')[2]
    if not var or any(t.get('name','').endswith(' – '+var) for t in tr): return
    full={n for n,_,_ in KNOWN.values() if n.endswith(' – '+var)}
    for t in tr:
        if t.get('skipped') or t['end_seen']: continue            # the whole name was seen without the variant
        q=norm(t['raw']); m=[n for n in full if len(q)>=6 and max(fuzz.ratio(q,norm(n)[:len(q)+d]) for d in (-1,0,1))>=88]
        if len(m)==1: t.update(name=m[0],level='',flags=[]); return

def read_segment(s,total,shots,col=None):
    solid=[r for r in s if r['p'][3]>=195] or s[-2:]; usable=[r for r in s if r['p'][3]>=SOLID] or s[-2:]
    col=s[-1]['slot'][0] if col is None else col; pick=[solid[i] for i in sorted({0 if len(solid)<3 else 1,len(solid)//2,len(solid)-1})]
    for j in [len(solid)//2,-1,len(solid)*3//4,len(solid)//4]:           # another frame if this one was mid-fade
        name,ok,raw=species(dec(solid[j]['c']['head']))
        if ok: break
    sk=ac=None; sk,o1=digit([dec(r['c']['skill']) for r in pick]); ac,o2=digit([dec(r['c']['act']) for r in pick])
    fu,o3=fusion([dec(r['c']['fus']) for r in pick]); mid=solid[len(solid)//2]; n=int(np.median([sum(k[0]=='t' and k[1:].isdigit() for k in r['c']) for r in solid])); n=min(n,int(np.median([sum(k[0]=='t' and k[1:].isdigit() for k in r['c']) for r in solid[-3:]])))
    tr=[]
    for i in range(n):
        cs=[dec(r['c'][f't{i}']) for r in usable if f't{i}' in r['c']]
        if cs:
            t=read_trait(cs,name)
            if 'unknown trait' in t['flags'] and f't{i}' not in solid[-1]['c']: continue   # background showing through while the popup faded in
            tr.append(t)
    use_variant(name,tr)
    fl=[]; var=as_trait(name).partition(' – ')[2]
    if var and not any(t.get('name','').endswith(' – '+var) for t in tr): fl.append(f'the name says {var}, but no {var} trait was read')
    if not ok: fl.append('species unclear')
    if not o1 or sk not in list('12345'): fl.append('skill rating unclear')
    if not o2 or ac not in list('12345'): fl.append('activity rating unclear')
    if not o3: fl.append('fusion chances unclear')
    if any('guess' in r for r in s): fl.append('storage position unclear')
    if len(solid)<4: fl.append('seen very briefly')
    tr=[t for t in tr if t['raw'].strip()]; kept=[t for t in tr if not t.get('skipped')]
    for t in kept: fl+=[f"{t['name']}: {x}" for x in t['flags']]
    d=dict(row=0,col=col+1,slot=0,species=name,type=kind(dec(mid['c']['tag'])),skill=sk,activity=ac,fusion=fu,
        traits=[dict(name=t['name'],level=t['level'],color=t['color'],raw=t['raw'],end_seen=t['end_seen']) for t in kept],
        skipped=[t['raw'] for t in tr if t.get('skipped')],flags=fl,time=round(s[0]['t'],2),seen=round(s[-1]['t']-s[0]['t'],2),margin=0)
    if shots:
        c=mid['c']; W=500
        def fit(im): return cv2.copyMakeBorder(im,0,2,0,max(0,W-im.shape[1]),cv2.BORDER_CONSTANT)[:, :W]
        rows=[fit(dec(c['head'])),fit(np.hstack([dec(c['skill']),dec(c['act']),dec(c['fus'])]))]+[fit(np.hstack([dec(solid[-1]['c'][f't{j}']) for j in range(i,min(i+2,n)) if f't{j}' in solid[-1]['c']])) for i in range(0,n,2) if f't{i}' in solid[-1]['c']]
        d['shot']=f"{int(time.time()*1000)}_{int(s[0]['t']*100)}.jpg"; cv2.imwrite(os.path.join(shots,d['shot']),np.vstack(rows),[1,85])
    return d

def same(a,b): return (a['species'],a['skill'],a['activity'])==(b['species'],b['skill'],b['activity'])

def place(looks,seg,total,saved):
    """Row and slot of every look, from the outline, the scrollbar and the looks before and after it. -> scroll by frame time"""
    P=[(np.median(np.stack([r['bar'] for r in s]),0),int(np.median([r['slot'][1] for r in s]))) for s in seg]
    old={d['slot']:d for d in saved or [] if d['slot']<=(total or 336) and 'storage position unclear' not in d['flags']}; X=None
    if old:                                                       # adding to a list: what is saved there helps to find the row
        X=[{row:3 for row in range(56) if (o:=old.get(row*D.COLS+d['col'])) and not same(o,d)} for d in looks]
    at={}
    for d,s,(_,y),(scroll,sure) in zip(looks,seg,P,D.track(P,total or 336,[d['col'] for d in looks],X)):
        row=int(round((y-D.GY+scroll)/D.PITCH)); d.update(row=row+1,slot=row*D.COLS+d['col'],margin=round(sure,1))
        if sure<1: d['flags']=list(dict.fromkeys(d['flags']+['storage position unclear']))
        else: at.update({r['t']:scroll for r in s}); at.update({(r['t'],'y'):y for r in s})
    return at

def merge(a,b):
    """Two looks at the same slot: keep the longer look, fill levels the other one saw."""
    if b.get('linked') and 'linked' not in a: a['linked']=True
    if a.get('linked') and 'linked' not in b: b['linked']=True
    if (a['species'],a['skill'],a['activity'])!=(b['species'],b['skill'],b['activity']):
        k=a if a['seen']>=b['seen'] else b; k['flags']=list(dict.fromkeys(k['flags']+['two different readings for this slot'])); return k
    k,o=(a,b) if (a['seen'],-len(a['flags']))>=(b['seen'],-len(b['flags'])) else (b,a)
    if 'storage position unclear' not in o['flags']: k['flags']=[f for f in k['flags'] if f!='storage position unclear']
    for t in k['traits']:
        if t['level']=='X':
            for u in o['traits']:
                if u['name']==t['name'] and u['level']!='X': t['level']=u['level']
    return k

def read_video(path,progress=lambda p,m:None,shots=None,saved=None):
    t0=time.time(); fr=frames(path,progress); progress(.76,'Reading the text'); total=total_count(fr)
    seg=[s for s in segments(fill_slots(fr)) if len(s)>=3 and max(r['p'][3] for r in s)>=SOLID]; by={}; looks=[]; away=outside(fr); lost=0
    if seg: n=len(away); away=[a for a in away if a[1]]; lost=n-len(away)   # next to a storage recording, a popup without any outline is not trusted
    N=len(seg)+len(away); step=lambda k:progress(.76+.24*k/N,f'Reading the text ({k} of {N})')
    for i,s in enumerate(seg): looks.append(read_segment(s,total,shots)); step(i+1)
    extra=[]; views=[]
    for i,(s,o,pan,chain,at) in enumerate(away):
        d=read_segment(s,total,shots,-1); d['linked']=chain; d['at']=at; v=(None if pan is None else cv2.imdecode(pan,0),o); step(len(seg)+i+1)
        k=next((k for k in range(len(extra)) if (extra[k]['at'][0],extra[k]['at'][3])==(at[0],at[3]) and same(extra[k],d) and extra[k]['fusion']==d['fusion'] and o and any(w[1] and D.moved(w,v) for w in views[k])),None)
        if k is None: extra.append(d); views.append([v])
        else: extra[k]=merge(extra[k],d); views[k].append(v)
    at=place(looks,seg,total,saved) if seg else {}
    for i,d in enumerate(looks):
        near=[x for x in looks[max(0,i-2):i+3] if x is not d]
        if 'storage position unclear' in d['flags'] and any(abs(x['slot']-d['slot'])==1 for x in near) and all(x['slot']!=d['slot'] or x['species']==d['species'] for x in looks): d['flags'].remove('storage position unclear')
    first=sorted([(d['time'],*d['at']) for d in extra]+[(d['time'],'storage','',total,0) for d in looks[:1]],key=lambda x:x[0]); places=[]   # in the order they were shown
    for _,kind_,name,n,no in first:
        if not any((q['kind'],q['no'])==(kind_,no) for q in places): places.append(dict(kind=kind_,no=no,name=name,count=n))
    chain=linked_slots(fr,at)
    for d in looks:
        if d['slot'] in chain: d['linked']=True
    for d in looks: by[d['slot']]=merge(by[d['slot']],dict(d)) if d['slot'] in by else dict(d)
    return dict(total=total,deviants=[by[k] for k in sorted(by)],looks=looks,extra=extra,places=places,unplaced=lost,outside=len(away),seconds=round(time.time()-t0,1))

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    r=read_video(sys.argv[1]); json.dump(r,open(sys.argv[2],'w',encoding='utf8'),indent=1,ensure_ascii=False)
    print('total',r['total'],'found',len(r['deviants']),'in',r['seconds'],'s')
    print('outside storage',len(r['extra']),'from',r['outside'],'looks, without a place',r['unplaced'],*[(q['kind'],q['no'],q['name'],q['count'],sum((d['at'][0],d['at'][3])==(q['kind'],q['no']) for d in r['extra'])) for q in r['places']])
    for d in r['looks']+r['extra']:
        print(f"{d['time']:5.1f}s {d['seen']:4.1f}s r{d['row']}c{d['col']} m{d['margin']:<5} {d['species']} [{d['type']}] {d['skill']}/{d['activity']} F:{d['fusion']} | "+'; '.join(f"{t['name']} ({t['level']}) <{t['raw']}>" for t in d['traits'])+(f"  SKIP {d['skipped']}" if d['skipped'] else '')+(f"  !! {d['flags']}" if d['flags'] else ''))
