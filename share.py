"""Fusion history, tested chances, and named files to share. Files from other people are checked and only ever treated as text."""
import json, os, re, time, uuid, io
import fusion as F
LIMIT=30_000_000; KINDS=('animal','item','mutagen'); HARD=('Easy','Medium','Hard','Very hard','')
def s(v,n=80): return re.sub(r'[\x00-\x1f]',' ',str(v if v is not None else ''))[:n].strip()
def whole(v,hi=9999):
    try: return max(0,min(hi,int(v)))
    except (TypeError,ValueError): return 0
def rate(v): v=str(v); return v if v in('1','2','3','4','5') else ''
def traits(L): return [dict(name=s(t.get('name')),level=s(t.get('level'),1)) for t in (L if isinstance(L,list) else [])[:12] if isinstance(t,dict) and s(t.get('name'))]
def mini(d): return dict(species=s(d.get('species')),type=d.get('type') if d.get('type') in F.TYPES else '?',skill=rate(d.get('skill')),activity=rate(d.get('activity')),traits=traits(d.get('traits')))
def item(i): return dict(kind=i.get('kind') if i.get('kind') in KINDS else 'item',name=s(i.get('name')),trait=s(i.get('trait')))

# ---------- history ----------
def entry(e):
    """One fusion, cleaned. None if it is not usable."""
    if not isinstance(e,dict) or not all(isinstance(e.get(k),dict) for k in('a','b','baby')): return None
    r=dict(id=s(e.get('id'),40) or uuid.uuid4().hex,when=s(e.get('when'),20),a=mini(e['a']),b=mini(e['b']),baby=mini(e['baby']),fodder=[item(f) if 'trait' in f else mini(f) for f in (e.get('fodder') if isinstance(e.get('fodder'),list) else [])[:3] if isinstance(f,dict)])
    return r if all(r[k]['species'] and r[k]['skill'] and r[k]['activity'] for k in('a','b','baby')) else None
def fact(d): return F.item_fact({**d,'id':0}) if 'trait' in d else F.fact({**d,'slot':0})
def where(v,lo,hi): return 'Same as the higher parent' if v==hi else 'Same as the lower parent' if v==lo else 'Above both parents' if v>hi else 'Below both parents' if v<lo else 'Between the two'
ORDER=['Same as the higher parent','Same as the lower parent','Between the two','Above both parents','Below both parents']
def verdict(n,hits,p):
    if p<=0 or p>=1:
        wrong=hits if p<=0 else n-hits
        return 'Does not fit' if wrong>=2 else 'Suggested' if n<30 or wrong else 'Confirmed'
    if n<30: return 'Suggested'
    z=2.576; q=hits/n; m=1+z*z/n; c=(q+z*z/(2*n))/m; w=z*((q*(1-q)/n+z*z/(4*n*n))**.5)/m     # 99% range for the real chance
    return 'Does not fit' if not c-w<=p<=c+w else 'Confirmed' if n>=100 and n*min(p,1-p)>=10 and w<=.12 else 'Fits so far'
def chances(H):
    """Each suggested chance next to what the recorded fusions really gave."""
    R={}
    def add(g,rule,p,hit,order): k=R.setdefault((g,rule),[0,0,0.0,order]); k[0]+=1; k[1]+=bool(hit); k[2]+=p
    def ratings(g,odds,lo,hi,v):
        c={}
        for x in range(1,6): c[where(x,lo,hi)]=c.get(where(x,lo,hi),0)+odds[x]
        for i,k in enumerate(ORDER):
            if c.get(k) or v is not None and where(v,lo,hi)==k: add(g,k,c.get(k,0),v is not None and where(v,lo,hi)==k,i)
    for e in H:
        a,b,y=fact(e['a']),fact(e['b']),fact(e['baby']); fo=[fact(f) for f in e['fodder']]
        sp=F.species_odds(a,b,fo)
        if y['sp'] not in sp: continue
        if len(sp)==2: m=max(sp,key=sp.get); add('Species',f'Species with {sp[m]*100:.0f}% of the shares',sp[m],y['sp']==m,-sp[m])
        ty=a['type'] if y['sp']==a['sp'] else b['type']; got=(y['general'],tuple(k for k,_ in y['typed']),y['deviated'])
        for i,r in enumerate(F.slots(a,b,fo,ty,y['sp'])):
            o={k:p for k,p in r.items() if k}
            if not o or any(k[1]=='X' for k in o): continue
            k=max(o,key=o.get); alone=len(o)==1; add('Traits',('Against nothing' if alone else 'Against another trait')+f', {o[k]*100:.0f}%',o[k],k in got[i],(0 if alone else 10)+o[k])
        A,B=[int(e[k]['skill']) for k in 'ab']; q,known=F.skill(A,B); ratings('Skill, one parent has a 5' if known else 'Skill, other pairs',q,min(A,B),max(A,B),int(e['baby']['skill']))
        A,B=[int(e[k]['activity']) for k in 'ab']; ratings('Activity',F.activity(A,B),min(A,B),max(A,B),int(e['baby']['activity']))
    out=[dict(group=g,rule=r,expected=p/n,seen=h/n,n=n,hits=h,status=verdict(n,h,p/n),order=o) for (g,r),(n,h,p,o) in R.items()]
    have={(x['group'],x['rule']) for x in out}; base=[('Species',f'Species with {p*100:.0f}% of the shares',p,-p) for p in(.5,2/3,.75,.8)]+[('Traits',f'Against nothing, {p*100:.0f}%',p,p) for p in(.5,.6,.7,.8,1)]+[('Traits',f'Against another trait, {p*100:.0f}%',p,10+p) for p in(1/3,.5,2/3,.75,.8)]
    for g,o in(('Activity',F.activity(3,5)),('Skill, one parent has a 5',F.skill(3,5)[0])):
        if not any(x['group']==g for x in out):
            c={}
            for x in range(1,6): c[where(x,3,5)]=c.get(where(x,3,5),0)+o[x]
            base+=[(g,k,c[k],i) for i,k in enumerate(ORDER) if c.get(k)]
    out+=[dict(group=g,rule=r,expected=p,seen=None,n=0,hits=0,status='Suggested',order=o) for g,r,p,o in base if (g,r) not in have]
    G=['Species','Traits','Activity','Skill, one parent has a 5','Skill, other pairs']; return sorted(out,key=lambda x:(G.index(x['group']),x['order']))

# ---------- files ----------
PARTS=('deviants','items','projects','prices','history','traits','chances')
def package(name,uid,parts,cat,items,hist,traitrows,odds,prices):
    p={}
    if 'prices' in parts: p['prices']=prices
    if 'deviants' in parts: p['deviants']=dict(total=cat.get('total',0),list=[{**{k:d.get(k) for k in('slot','row','col','species','type','skill','activity','fusion')},'added':bool(d.get('added')),'place':d.get('place') or '','linked':bool(d.get('linked')),'traits':[dict(name=t['name'],level=t['level']) for t in d['traits']]} for d in cat['deviants']])
    if 'items' in parts: p['items']=[{k:i.get(k,'') for k in('kind','name','trait','count','hard','where')} for i in items]
    if 'history' in parts: p['history']=hist
    if 'traits' in parts: p['traits']=traitrows
    if 'chances' in parts: p['chances']=[{k:v for k,v in o.items() if k!='order'} for o in odds]
    return dict(app='Deviant Master',version=1,name=name,uid=uid,when=time.strftime('%Y-%m-%d %H:%M'),parts=p)
def read(path):
    """Open someone's file and keep only the fields this program knows."""
    if os.path.getsize(path)>LIMIT: raise ValueError('That file is too big to be a Deviant Master file.')
    try: j=json.load(open(path,encoding='utf-8-sig'))
    except (ValueError,UnicodeDecodeError,RecursionError): raise ValueError('That is not a Deviant Master file.')
    if not isinstance(j,dict) or j.get('app')!='Deviant Master' or not isinstance(j.get('parts'),dict): raise ValueError('That is not a Deviant Master file.')
    if whole(j.get('version'))>1: raise ValueError('That file comes from a newer Deviant Master. Update this one first.')
    p=j['parts']; o=dict(name=s(j.get('name'),40) or 'No name',uid=re.sub(r'[^0-9a-f]','',s(j.get('uid'),40)),when=s(j.get('when'),20),parts={}); lst=lambda v,n:[x for x in v if isinstance(x,dict)][:n] if isinstance(v,list) else []
    if not o['uid']: raise ValueError('That is not a Deviant Master file.')
    d=p.get('deviants')
    if isinstance(d,dict):
        L=[]; seen=set()
        for x in lst(d.get('list'),5000):
            n=whole(x.get('slot'),99999); m=mini(x)
            if n and n not in seen and m['species']: seen.add(n); L.append({**m,'slot':n,'row':whole(x.get('row')),'col':whole(x.get('col'),6),'fusion':x['fusion'] if x.get('fusion') in('0','1','2','3','4','5','Cannot be fused') else '','added':x.get('added') is True,'place':s(x.get('place'),40),'linked':x.get('linked') is True,'flags':[],'skipped':[]})
        o['parts']['deviants']=dict(total=whole(d.get('total'),1000),list=L)
    if 'items' in p: o['parts']['items']=[{**item(i),'count':whole(i.get('count'),999),'hard':i.get('hard') if i.get('hard') in HARD else '','where':s(i.get('where'),300)} for i in lst(p['items'],500) if s(i.get('name')) and s(i.get('trait'))]
    if 'prices' in p:
        import prices
        o['parts']['prices']=[x for x in map(prices.clean,lst(p['prices'],20000)) if x]
    if 'history' in p: o['parts']['history']=[e for e in map(entry,lst(p['history'],20000)) if e]
    if 'traits' in p: o['parts']['traits']=[dict(trait=s(t.get('trait')),slot=s(t.get('slot'),20),levels=whole(t.get('levels'),9),effect=s(t.get('effect'),200)) for t in lst(p['traits'],1000) if s(t.get('trait'))]
    if not o['parts']: raise ValueError('There is nothing in that file to bring in.')
    return o

def workbook(sheets):
    """Excel file with one sheet per list; everything is written as plain text or numbers."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    w=Workbook(); w.remove(w.active)
    for title,rows in sheets:
        h=w.create_sheet(title[:31])
        for r,row in enumerate(rows,1):
            for c,v in enumerate(row,1):
                x=h.cell(r,c); num=isinstance(v,(int,float)) and not isinstance(v,bool); x.value=v if num else s(v,2000)
                if not num: x.data_type='s'
                if r==1: x.font=Font(bold=True)
                if isinstance(v,float): x.number_format='0.0%'
        h.freeze_panes='A2'
        for c in range(1,len(rows[0])+1): h.column_dimensions[get_column_letter(c)].width=min(60,max(9,*(len(str(q[c-1] if q[c-1] is not None else '')) for q in rows))+2)
    b=io.BytesIO(); w.save(b); return b.getvalue()
