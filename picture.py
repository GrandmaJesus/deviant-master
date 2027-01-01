"""Read one deviant from a single screenshot (the whole screen, or a snip around the popup). Everything runs locally."""
import cv2, numpy as np, os, re, time
import reader as R, detect as D
fuzz=R.fuzz; GAP=17                                              # empty columns between the end of a scrolling name and its next start

def find(im):
    """-> game-sized canvas holding the popup, popup x, y, the picture's bottom edge on that canvas, and whether it is linked"""
    h,w=im.shape[:2]; best=None
    for k in dict.fromkeys([round(D.H/h,4) if h>=700 and w>h else 1.0,1.0,1.3333,.6667,1.7778,.9]):
        if h*k<150 or w*k<300 or h*k>4400: continue
        f=im if k==1 else cv2.resize(im,None,fx=k,fy=k,interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_CUBIC)
        p=D.popup(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY))
        if p and (best is None or p[2]>best[1][2]+.01): best=(f,p)
        if best and best[1][2]>.93: break
    if best is None: raise ValueError('No deviant popup was found in this picture. Hover a deviant in storage so its popup shows, then take the screenshot.')
    f,(x,y,_,con)=best; h,w=f.shape[:2]; chain=D.linked(f)
    if con<R.SOLID: raise ValueError('The popup was still fading in. Take the screenshot again once it is fully visible.')
    if x+12<0 or y-60<0 or x+552>w or y+182>h: raise ValueError('Part of the popup is cut off in this picture. Include all of it, from the name down to the traits.')
    X,Y=100,200; c=np.zeros((D.H,D.W,3),np.uint8); x0,y0=max(0,x-X),max(0,y-Y); s=f[y0:y0+D.H-Y,x0:x0+D.W-X]; oy,ox=max(0,Y-y),max(0,X-x)
    c[oy:oy+s.shape[0],ox:ox+s.shape[1]]=s; return c,x-x0+ox,y-y0+oy,h-y0+oy,chain

def pieces(g):
    m=R.ink(g); xs=np.where(m)[0]; out=[]
    for x in xs:
        if out and x-out[-1][1]<=GAP: out[-1][1]=int(x)
        else: out.append([int(x),int(x)])
    return m,out

def compare(q,k,cut_l,cut_r):
    if len(k)<len(q)-1: return fuzz.ratio(q,k)-8
    if cut_l and cut_r: return fuzz.partial_ratio(q,k) if len(q)<=len(k) else fuzz.ratio(q,k)
    n=[max(1,len(q)+d) for d in (-1,0,1)]
    if cut_r: return max(fuzz.ratio(q,k[:a]) for a in n)
    if cut_l: return max(fuzz.ratio(q,k[-a:]) for a in n)
    return fuzz.ratio(q,k)

def own_names(base,var,guess=True):
    out=[]
    for r in R.ROWS:
        if r['category']=='Variant' and r['trait']==var:
            for w in r['effect_or_variant'].split(','):
                nm=re.sub(r'\(.*?\)','',w).strip().split(' - ')[0]; al=re.findall(r'\((.*?)\)',w)
                if nm and nm in base: out+=[f'{a} – {var}' for a in al] or [f'{nm} – {var}',f'{base} – {var}']
    return out or ([f'{base} – {var}'] if guess else [])

def read_trait(c,who=''):
    """One look at a trait box. The name may be scrolling, so either end of it can be out of sight."""
    who=R.as_trait(who)
    g=cv2.cvtColor(c,cv2.COLOR_BGR2GRAY)[3:39,R.TX0:R.TX1]; m,ps=pieces(g); W=len(m); got=[]
    r=dict(raw='',end_seen=False,color=R.tint(c[4:38,44:50]),flags=[])
    for a,b in ps:
        if b-a<6 and len(ps)>1: continue
        cut_r=b>=W-GAP; img=cv2.copyMakeBorder(g[:,max(0,a-8):b+9],6,6,8,12,cv2.BORDER_REPLICATE); t,conf=R.ocr(cv2.cvtColor(img,cv2.COLOR_GRAY2BGR)); t=t.replace('—','–').strip()
        w=1
        while w<=b and m[b-w]: w+=1
        if t: got.append(dict(t=t,conf=conf,cut_l=a<=GAP,cut_r=cut_r,whole=not cut_r or W-1-b>=3 or w>=11))
    r['raw']=' … '.join(p['t'] for p in got)
    if not got: r.update(name='?',level='X',flags=['unknown trait']); return r
    if R.is_scp(c) and not any('chaos' in R.norm(p['t']) or 'infras' in R.norm(p['t']) for p in got): r.update(name=r['raw'],skipped=True); return r
    base,_,var=who.partition(' – '); cand={}; mine={n for v in R.VAR.values() for n in own_names(base,v,False)}|({who} if var else set())
    names={**R.KNOWN,**({R.norm(who):(who,0,'Variant')} if var else {})}
    for k,(n,lv,cat) in names.items():
        if cat=='Variant' and who and n not in mine: continue     # special traits belong to certain species
        if ' – ' in n and cat!='Variant' and who and 'Purple' not in n and not who.endswith(' – '+n.partition(' – ')[2]): continue   # a Prism trait only comes on a deviant named Prism
        tot=ln=0; lev=None
        for p in got:
            q=R.norm(p['t']); mm=re.match(r'^(.*?)(\d)$',q); dig=None
            opts=[(q,None)]+([(mm.group(1),mm.group(2))] if mm and lv and (mm.group(1) or len(got)>1) else [])
            s=-1
            for x,d in opts:
                v=max(compare(x,k,cl,p['cut_r'] and not d)-cl for cl in ((True,False) if p['cut_l'] else (False,))) if x else 100
                if v>s or v==s and d: s,dig=v,d
            if dig and p['whole'] and int(dig)<=max(lv,1): lev=dig
            elif not p['cut_r'] and lv and not dig: lev=lev or R.NO_NUMBER.get(n) or None
            tot+=s*max(1,len(q)); ln+=max(1,len(q))
        s=tot/ln
        if n not in cand or s>cand[n][0]: cand[n]=(s,lv,lev,cat)
    o=sorted(cand.items(),key=lambda z:-z[1][0])
    if var:                                                      # the deviant's own name says which special trait it has
        full=[z for z in o if z[0] in own_names(base,var)]
        if full and (o[0][0]==var or o[0][0].endswith(' – '+var) or full[0][1][0]>=o[0][1][0]-5): o=full+[z for z in o if z not in full and z[0]!=var and not z[0].endswith(' – '+var) and not any(f[0].startswith(z[0]+' – ') for f in full)]; o=[(o[0][0],(max(z[1][0] for z in o[:1]),)+o[0][1][1:])]+o[1:]
    n,(s,lv,lev,cat)=o[0]
    if cat.startswith('Ignored') and s>85: r.update(name=r['raw'],skipped=True); return r
    letters=sum(len(re.sub(r'\d','',R.norm(p['t']))) for p in got)
    if s<78 or max(p['conf'] for p in got)<.5: r.update(name=r['raw'],level='X',flags=['unknown trait']); return r
    near=[a for a,v in o[1:] if s-v[0]<4 and not v[3].startswith('Ignored')]
    if len(near)>3 or letters<3: r['flags'].append('name unclear')
    elif near: r['flags'].append('could also be '+' or '.join(near))
    elif s<88: r['flags'].append('name unclear')
    r['end_seen']=any(not p['cut_r'] for p in got); r.update(name=n,level=(lev or 'X') if lv else ''); return r

def where(im):
    """-> (kind of place, its name, item count) for a picture of the whole screen, or None for a snip or the large storage"""
    h,w=im.shape[:2]
    if h<700 or abs(w/h-16/9)>.02: return None
    f=D.normalise(im); g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
    if D.shelves(g):
        m=re.search(r'(\d{1,3})\s*/\s*\d{2,3}',R.ocr(f[D.STOCK])[0]); t,c=R.ocr(f[D.TITLE]); q=R.sign(t if c>.8 else '',int(m.group(1)) if m else None); return ('shop',q['name'],q['count'])
    if D.slot(f): return None
    o=D.outline(f,D.popup(g)); return (D.place(o,False),'',None) if o else None

def read_picture(im,shots=None):
    f,x,y,bottom,chain=find(im); c=R.crops(f,x,y)
    if c is None: raise ValueError('The popup could not be read in this picture.')
    fl=[]; name,ok,_=R.species(c['head']); sk,_=R.digit([c['skill']]); ac,_=R.digit([c['act']]); fu,_=R.fusion([c['fus']])
    n=sum(k[0]=='t' and k[1:].isdigit() for k in c); hd=fuzz.ratio(R.norm(R.ocr(f[y+198:y+240,x+16:x+150])[0]),'traits')>=70
    if not hd: n=0                                                # no Traits heading, so what follows are its skills
    elif not n: fl.append('traits could not be seen')
    tr=[read_trait(c[f't{i}'],name) for i in range(n)]
    R.use_variant(name,[t for t in tr if 'name' in t]); tr=[t for t in tr if t['raw'].strip()]; kept=[t for t in tr if not t.get('skipped')]; var=R.as_trait(name).partition(' – ')[2]
    if var and not any(t['name'].endswith(' – '+var) for t in kept): fl.append(f'the name says {var}, but no {var} trait was read')
    if not ok: fl.append('species unclear')
    if sk not in list('12345'): fl.append('skill rating unclear')
    if ac not in list('12345'): fl.append('activity rating unclear')
    if not fu: fl.append('fusion chances unclear')
    at=where(im)
    if chain is None and (at or [''])[0]!='shop' and fu.isdigit() and fu!='0': fl.append('linked unclear')
    if bottom<y+254+58*((n+1)//2)+42: fl.append('the bottom of the popup is cut off, so a trait may be missing')
    for t in kept: fl+=[f"{t['name']}: {a}" for a in t['flags']]
    d=dict(row=0,col=0,slot=0,added=True,species=name,type=R.kind(c['tag']),skill=sk,activity=ac,fusion=fu,linked=bool(chain),traits=[{k:t[k] for k in('name','level','color','raw','end_seen')} for t in kept],skipped=[t['raw'] for t in tr if t.get('skipped')],flags=fl)
    if at: d['at']=at
    if shots:
        fit=lambda i:cv2.copyMakeBorder(i,0,2,0,max(0,500-i.shape[1]),cv2.BORDER_CONSTANT)[:, :500]
        rows=[fit(c['head']),fit(np.hstack([c['skill'],c['act'],c['fus']]))]+[fit(np.hstack([c[f't{j}'] for j in range(i,min(i+2,n))])) for i in range(0,n,2)]
        os.makedirs(shots,exist_ok=True); d['shot']=f"{int(time.time()*1000)}_added.jpg"; cv2.imwrite(os.path.join(shots,d['shot']),np.vstack(rows),[1,85])
    return d
