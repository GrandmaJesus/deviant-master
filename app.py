"""Deviant Master: a window for reading storage recordings and searching the result. Everything stays on this PC."""
import json, os, sys, threading, time, uuid, csv, io, shutil, secrets, ctypes, multiprocessing, traceback, base64, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from version import VERSION
HERE=os.path.dirname(os.path.abspath(__file__)); DATA=os.environ.get('DEVIANT_DATA') or os.path.join(os.path.dirname(sys.executable) if getattr(sys,'frozen',False) else HERE,'data'); SHOTS=os.path.join(DATA,'shots'); DB=os.path.join(DATA,'catalog.json')
TOKEN=secrets.token_hex(16); LOCK=threading.RLock()
JOB={'running':False,'pct':0,'msg':'','error':'','done':0}
EMPTY={'total':0,'deviants':[],'source':[],'note':''}

RENAMED={'Azure Dragon':'Chefosaurus Rex'}                        # same as in reader.py, for lists saved before the program knew
OTHER={'Displaced Fairy Tale':'Twisted Fairy Tale','Dappled Light':'Lights and Shadows','Normal':'Purple','Diamond Count':'Diamond Duke'}     # the game calls these versions one thing in the deviant's name and another in its trait
CUP='No Such Thing As a Small Cup'                             # saved as an unknown, cut off name before the program knew this trait
def load():
    try:
        c=json.load(open(DB,encoding='utf8'))
        for d in c['deviants']:
            for t in d['traits']:
                if t['name']!=CUP and t['name'].startswith('No Such Thing'): d['flags']=[x for x in d.get('flags',[]) if x!=t['name']+': unknown trait']; t.update(name=CUP,level='')
                if t['name'].endswith('Twister Fairy Tale'): t['name']=t['name'].replace('Twister','Twisted')
            v=d['species'].partition(' – ')[2]
            if v in OTHER and any(t['name'].endswith(OTHER[v]) for t in d['traits']): d['flags']=[x for x in d.get('flags',[]) if x not in('species unclear',f'the name says {v}, but no {v} trait was read')]
            if d['species'] in RENAMED: d['species']=RENAMED[d['species']]; d['flags']=[x for x in d.get('flags',[]) if x!='species unclear']
        return c
    except FileNotFoundError: return json.loads(json.dumps(EMPTY))
def store(c):
    os.makedirs(DATA,exist_ok=True); t=DB+'.tmp'; text=json.dumps(c,indent=1,ensure_ascii=False,default=lambda v:v.item() if hasattr(v,'item') else str(v))   # plain numbers from numpy ones
    with open(t,'w',encoding='utf8') as f: f.write(text)
    os.replace(t,DB)
def backup():
    if os.path.exists(DB):
        b=os.path.join(DATA,'backups'); os.makedirs(b,exist_ok=True); t=time.time()
        while os.path.exists(p:=os.path.join(b,time.strftime('catalog %Y-%m-%d %H-%M-%S.json',time.localtime(t)))): t+=1
        shutil.copy2(DB,p)

SETTINGS=os.path.join(DATA,'settings.json'); FIRST=10001; READ=threading.Lock(); WATCH={'id':''}; PLAN={'pct':0}
OLDBAD=('Feeling Blue','Worn-out','Lazy Bones','Slacking Off','Baffling Behavior','Holding the Team Back')     # all the program knew up to 2.1
def settings():
    import fusion
    try: s=json.load(open(SETTINGS,encoding='utf8'))
    except (FileNotFoundError,ValueError): s={}
    for n,t in enumerate(s.get('targets',[])): t.setdefault('id',f'p{n+1}'); t.setdefault('count',1)
    s.setdefault('bad',list(fusion.BAD)); s.setdefault('name','')
    new=[t for t in fusion.BAD if t not in s.get('badknown',OLDBAD)]; s['bad']+=[t for t in new if t not in s['bad']]; s['badknown']=list(fusion.BAD)     # a bad trait the program just learned joins the player's own list once
    fresh='uid' not in s or 'seen' not in s
    if 'seen' not in s:                                           # the version they last saw the notes of. A new player has nothing to catch up on
        import news
        s['seen']=news.before() if 'uid' in s or os.path.exists(DB) else VERSION
    if 'uid' not in s: s['uid']=uuid.uuid4().hex
    if 'items' not in s: s['items']=[dict(id=f'i{n+1}',kind='animal' if a in fusion.ANIMALS else 'item',name=a,trait=t,count=0) for n,(a,t) in enumerate(fusion.ITEMS)]+[dict(id=f'm{n+1}',kind='mutagen',name=f'{t} Mutagen',trait=t,count=0) for n,t in enumerate(('Chaos','Aberrant Progeny','Gravity Abyss','Lunar Oracle'))]
    for i in s['items']:
        i.setdefault('hard','Very hard' if i['kind']=='mutagen' else ''); i.setdefault('where','Only from other players right now. New ones may be months away.' if i['kind']=='mutagen' else '')
    if fresh: keep_settings(s)                                    # the program's own id has to stay the same, and so does the version it came from
    return s
def keep_settings(s):
    os.makedirs(DATA,exist_ok=True)
    with open(SETTINGS+'.tmp','w',encoding='utf8') as f: json.dump(s,f,indent=1,ensure_ascii=False)
    os.replace(SETTINGS+'.tmp',SETTINGS)
HIST=os.path.join(DATA,'history.json'); FRIENDS=os.path.join(DATA,'friends')
def history():
    try: return json.load(open(HIST,encoding='utf8'))
    except (FileNotFoundError,ValueError): return []
def keep_history(h):
    os.makedirs(DATA,exist_ok=True)
    with open(HIST+'.tmp','w',encoding='utf8') as f: json.dump(h,f,indent=1,ensure_ascii=False)
    os.replace(HIST+'.tmp',HIST)
PRICES=os.path.join(DATA,'prices.json')
def my_prices():
    try: return json.load(open(PRICES,encoding='utf8'))
    except (FileNotFoundError,ValueError): return []
def keep_prices(p):
    os.makedirs(DATA,exist_ok=True)
    with open(PRICES+'.tmp','w',encoding='utf8') as f: json.dump(p,f,indent=1,ensure_ascii=False)
    os.replace(PRICES+'.tmp',PRICES)
def all_prices(S,fr):
    seen={}
    for who,L,own in [(S['name'] or 'Me',my_prices(),True)]+[(f['name'],f['parts'].get('prices',[]),False) for f in fr]:
        for p in L: seen.setdefault(p['id'],{**p,'who':who,'own':own})
    return list(seen.values())
def friends():
    r=[]
    for f in sorted(os.listdir(FRIENDS) if os.path.isdir(FRIENDS) else []):
        if f.endswith('.json'):
            try: r.append(json.load(open(os.path.join(FRIENDS,f),encoding='utf8')))
            except (ValueError,OSError): log()
    return r
def trusted():
    """Real results that ship with the program: GrandmaJesus's own and those of players GrandmaJesus trusts."""
    import share
    if 'list' not in TRUSTED:
        try: L=json.load(open(os.path.join(HERE,'trusted.json'),encoding='utf8'))
        except (FileNotFoundError,ValueError): L=[]
        TRUSTED['list']=[{**c,'who':share.s(e.get('who'),40)} for e in L if (c:=share.entry(e))]
    return TRUSTED['list']
TRUSTED={}
def all_history(S,fr):
    """Everyone's fusions, each once, with whose they are. counts: whether the chances use it. A friend's do only when they are trusted."""
    seen={}; me=S['name'] or 'Me'; gone=set(S.get('forgot',[]))
    for who,L,own,ok in [(me,history(),True,True),(None,trusted(),False,True)]+[(f['name'],f['parts'].get('history',[]),False,f['uid'] in S.get('trust',[])) for f in sorted(fr,key=lambda f:f['uid'] not in S.get('trust',[]))]:
        for e in L:
            if e['id'] not in gone: seen.setdefault(e['id'],{**e,'who':who or e['who'],'own':own,'counts':ok,'shipped':who is None})
    return sorted(seen.values(),key=lambda e:e['when'],reverse=True)
def traitrows(S,c):
    import fusion
    T={r['trait']:r for r in fusion.ROWS if not r['category'].startswith(('Ignored','Variant'))}
    names=set(T)|{t['name'] for d in c['deviants'] for t in d['traits']}|{i['trait'] for i in S['items']}
    return [dict(trait=n,slot=fusion.slot_of(n),levels=int((T.get(n) or {}).get('highest_level_known') or 0),effect=(T.get(n) or {}).get('effect_or_variant','')) for n in sorted(names)]

def export(b):
    import webview, share
    parts=[p for p in share.PARTS if p in (b.get('parts') or [])]; kind=b.get('kind')
    if not parts: raise ValueError('Tick at least one list.')
    import ranks as rk
    with LOCK: c=load(); S=settings(); fr=friends(); own=history()
    if not S['name']: raise ValueError('Fill in your name first, so others can see whose list it is.')
    R=ranked(S); H=all_history(S,fr); odds=share.chances([e for e in H if e['counts']]); safe=re.sub(r'[^\w -]','',S['name']).strip() or 'My'; day=time.strftime('%Y-%m-%d')
    if kind=='share': data=json.dumps(share.package(S['name'],S['uid'],parts,named(c),S['items'],own,traitrows(S,c),odds,my_prices()),ensure_ascii=False,indent=1).encode(); f=dialog(webview.FileDialog.SAVE,save_filename=f'{safe} Deviant Master {day}.json',file_types=('Deviant Master file (*.json)',))
    else:
        people=[(S['name'],named(c),S['items'],traitrows(S,c))]+[(x['name'],dict(deviants=x['parts'].get('deviants',{}).get('list',[])),x['parts'].get('items',[]),x['parts'].get('traits',[])) for x in fr]; sh=[]; t=lambda d:', '.join((x['name']+' '+x['level']).strip() for x in d['traits']); num=lambda v:int(v) if str(v).isdigit() else v
        dn=lambda d:f"{d['species']} {d['skill']}/{d['activity']}"+(f" ({t(d)})" if d['traits'] else '') if 'species' in d else d['name']
        if 'deviants' in parts: sh.append(('Deviants',[['Whose','Where','Slot','Row','Position','Species','Type','Skill','Activity','Fusion chances','Traits','Rank','Rating','Locked','Linked','Needs checking']]+[[w,d.get('place') or ('' if d.get('added') else 'Large storage'),*(['Added','',''] if d.get('added') else [d['slot'],d['row'],d['col']]),d['species'],d['type'],num(d['skill']),num(d['activity']),num(d['fusion']),t(d),rk.SCALE[R.deviant(d,S['bad'])],R.score(d,S['bad']) if d['fusion']!='Cannot be fused' else '','Yes' if d.get('keep') else '','Yes' if d.get('linked') else '','; '.join(d.get('flags',[]))] for w,q,_,_ in people for d in q['deviants']]))
        if 'items' in parts: sh.append(('Items and mutagens',[['Whose','Kind','Name','Trait','How many','Rank','Difficulty','Where']]+[[w,i['kind'].capitalize(),i['name'],i['trait'],i['count'],rk.SCALE[R.item(i)],i['hard'],i['where']] for w,_,q,_ in people for i in q]))
        if 'projects' in parts:
            import targets
            L=[d for d in c['deviants'] if not any(x['level']=='X' for x in d['traits'])]; G={d['slot']:R.deviant(d,S['bad']) for d in L}; import groups; J=[groups.view(q,L,S['bad']) if q.get('kind')=='group' else targets.project(q,L,S['items'],G) for q in S.get('targets',[])]; N=targets.overview([q for g in J for q in (groups.parts(g,L,S['items'],G) if g['kind']=='group' else [g])],L,S['items'],G); nm=lambda g:g['name'] if g['kind']=='group' else f"{g['species']} {g['skill']}/{g['activity']} x{g['count']}"
            sh.append(('Projects',[['Needed','All projects','You have','Still to get']+[nm(g) for g in J]]+[[x['what'],x['total'],x['have'],x['get']]+[sum(n for i,n in x['each'] if i==g['id']) for g in J] for x in N]))
        if 'prices' in parts:
            import prices
            Q=prices.summary(all_prices(S,fr)); names=sorted({i['name'] for _,_,q,_ in people for i in q}|set(Q)); g=lambda n,k:Q[n][k] if n in Q and Q[n][k] is not None else 'N/A'; whole_=lambda v:int(v) if isinstance(v,float) and v==int(v) else str(v) if isinstance(v,float) else v
            sh.append(('Prices',[['Name','Lowest','Highest','Average','You paid on average','Price to look for','Prices noted']]+[[n,whole_(g(n,'low')),whole_(g(n,'high')),whole_(g(n,'average')),whole_(g(n,'paid')),whole_(g(n,'good')),Q[n]['n'] if n in Q else 0] for n in names]))
            sh.append(('Price notes',[['Whose','When','Name','Bought or seen','Price for one','How many']]+[[p['who'],p['when'],p['name'],p['how'].capitalize(),whole_(p['price']),p['count']] for n in Q for p in Q[n]['list']]))
        if 'history' in parts: sh.append(('Fusion history',[['Whose','When','Parent 1','Parent 2','Fodder','Baby','Counted in the chances']]+[[e['who'],e['when'],dn(e['a']),dn(e['b']),'; '.join(map(dn,e['fodder'])),dn(e['baby']),'Yes' if e['counts'] else 'No'] for e in H]))
        if 'traits' in parts: sh.append(('Traits',[['Whose list','Trait','Slot','Highest level','Rank','Rating','What it does']]+[[w,x['trait'],x['slot'].capitalize(),x['levels'] or '',rk.SCALE[R.trait(x['trait'])],R.points(x['trait']),x['effect']] for w,_,_,q in people for x in q]))
        if 'chances' in parts: sh.append(('Chances',[['About','Rule','Suggested','Seen','Fusions counted','Status']]+[[o['group'],o['rule'],float(o['expected']),float(o['seen']) if o['seen'] is not None else '',o['n'],o['status']] for o in odds]))
        data=share.workbook(sh); f=dialog(webview.FileDialog.SAVE,save_filename=f'{safe} Deviant Master {day}.xlsx',file_types=('Excel (*.xlsx)',))
    if f:
        try:
            with open(f,'wb') as o: o.write(data)
        except OSError: raise ValueError('Could not save there. If the file is open in Excel, close it and try again.')
    return {'path':f}

def bring_in():
    import webview, share
    f=dialog(webview.FileDialog.OPEN,file_types=('Deviant Master file (*.json)',))
    if not f: return {}
    j=share.read(f); S=settings()
    if j['uid']==S['uid']: raise ValueError('That is your own file, and your list is already here.')
    os.makedirs(FRIENDS,exist_ok=True); p=os.path.join(FRIENDS,j['uid']+'.json'); new=not os.path.exists(p)
    if not new:                                                  # a newer file replaces only the lists it contains
        try: j['parts']={**json.load(open(p,encoding='utf8'))['parts'],**j['parts']}
        except (ValueError,KeyError): pass
    with open(p+'.tmp','w',encoding='utf8') as o: json.dump(j,o,ensure_ascii=False)
    os.replace(p+'.tmp',p); return dict(name=j['name'],new=new,deviants=len(j['parts'].get('deviants',{}).get('list',[])),history=len(j['parts'].get('history',[])))

def record(a,b,fodder,baby):
    import share
    e=share.entry(dict(id=uuid.uuid4().hex,when=time.strftime('%Y-%m-%d %H:%M'),a=a,b=b,fodder=fodder,baby=baby))
    if not e: raise ValueError('That fusion could not be saved.')
    keep_history([e]+history())

def ranked(S):
    import ranks
    return ranks.Ranks(S.get('ranks'),S.get('points'))
def keep_locks(old,new):
    """A new recording can move things, so locks go to the same species with the same ratings and traits."""
    sig=lambda d:(d['species'],d['skill'],d['activity'],sorted((t['name'],t['level']) for t in d['traits'])); L=[sig(d) for d in old if d.get('keep')]; lost=0
    for o in old:
        if o.get('for') and (d:=next((d for d in new if not d.get('for') and sig(d)==sig(o)),None)): d['for']=o['for']
    for o in old:                                                # what the user said about the chain goes before what was seen
        if o.get('link_set') and (d:=next((d for d in new if not d.get('link_set') and sig(d)==sig(o) and bool(d.get('linked'))!=bool(o['linked'])),None)) and sum(sig(x)==sig(o) for x in new)==1: d.update(linked=o['linked'],link_set=True)
    for s in L:
        d=next((d for d in new if not d.get('keep') and sig(d)==s),None)
        if d: d['keep']=True
        else: lost+=1
    return lost

LABEL={'storage':'Large storage','bag':'Inventory','other':'Other menu'}
def sig(d): return (d['species'],d['skill'],d['activity'],d['fusion'],tuple(sorted(t['name'] for t in d['traits'])))
def shared(A,B):
    """How many of A are also in B, counting every copy"""
    B=[sig(d) for d in B]; n=0
    for d in A:
        if sig(d) in B: B.remove(sig(d)); n+=1
    return n
def new_place(c,kind,name='',count=None):
    """A place where deviants are kept. Vending machines without a name of their own are numbered."""
    P=c.setdefault('places',[])
    if kind=='shop' and not name:
        n=1
        while any(p['name']==f'Vending machine {n}' for p in P): n+=1
        name=f'Vending machine {n}'; named=False
    else: named=kind=='shop'
    if kind=='storage': i='storage'
    else:
        i=f'{kind}1'; n=1
        while any(p['id']==i for p in P): n+=1; i=f'{kind}{n}'
    p=dict(id=i,kind=kind,name=name or LABEL[kind],own=named,count=count); P.append(p); return p
def named(c):
    """The list with the names of the places filled in, for a file that leaves this PC"""
    N={p['id']:p['name'] for p in c.get('places',[])}; return {**c,'deviants':[{**d,'place':N.get(d.get('place'),'')} for d in c['deviants']]}
def find_place(c,q,L,taken=()):
    """The place in the list that a recording showed. A vending machine is a known one unless its name, count or deviants say otherwise."""
    P=[p for p in c.setdefault('places',[]) if p['kind']==q['kind'] and p['id'] not in taken]
    if q['kind']!='shop': return P[0] if P else None
    if q['name']: return next((p for p in P if p['name']==q['name']),None)
    best=None
    for p in P:
        if p.get('own'): continue
        M=[d for d in c['deviants'] if d.get('place')==p['id']]; n=shared(L,M); even=q['count'] is not None and q['count']==p.get('count')
        if even and (n or not M) or n and 2*n>=max(len(L),len(M)): best=max(best or (-1,),(n+.5*even,-P.index(p),p),key=lambda z:z[:2])
    return best and best[2]
def put_places(c,r,mode,when,into=None):
    """Everything that was not in the large storage goes to the place it was seen in, in the order it was shown. -> what happened, in words"""
    import reader
    told=[]; taken=set(); order=[]; P=c.setdefault('places',[])
    if P==[] and not r['deviants'] and any(not d.get('added') for d in c['deviants']): new_place(c,'storage')
    for q in r['places']:
        if q['kind']=='storage':
            if not any(p['id']=='storage' for p in c.setdefault('places',[])): new_place(c,'storage')
            order.append('storage'); continue
        L=[d for d in r['extra'] if (d['at'][0],d['at'][3])==(q['kind'],q['no'])]; p=into or find_place(c,q,L,taken); old=[] if not p else [d for d in c['deviants'] if d.get('place')==p['id']]; again=bool(old)
        if not p: p=new_place(c,q['kind'],q['name'],q['count'])
        if q['count'] is not None: p['count']=q['count']
        taken.add(p['id']); order.append(p['id']); L=[{k:v for k,v in d.items() if k!='at'} for d in L]; slot=max([FIRST-1]+[x['slot'] for x in c['deviants']]); n=0; had=list(old)
        if mode!='add' and old: keep_locks(old,L); c['deviants']=[d for d in c['deviants'] if d.get('place')!=p['id']]; had=[]
        for d in L:
            o=next((o for o in had if sig(o)==sig(d)),None)
            if o:                                                # each one in the list stands for one in the recording, so real twins are kept
                had.remove(o)
                if not o.get('checked'): i=next(i for i,x in enumerate(c['deviants']) if x is o); c['deviants'][i]={**reader.merge(dict(o),dict(d)),**{k:o[k] for k in('slot','row','col','added','place','kept','when','keep','for','linked','link_set') if k in o}}
                continue
            slot+=1; n+=1; c['deviants'].append({**d,'slot':slot,'row':0,'col':0,'added':True,'place':p['id'],'kept':True,'when':when})
        told.append(f"{p['name']}: {len(L)} read"+(f", {n} new" if again and mode=='add' else ', replacing what was there' if again else '')+(f", {p['count']} listed in the game" if p.get('count') and q['kind']=='shop' and len(L)<p['count'] else ''))
    if mode!='add':                                              # the places it showed change order among themselves, the others stay where they are
        at=[i for i,p in enumerate(P) if p['id'] in order]; L=sorted((P[i] for i in at),key=lambda p:order.index(p['id']))
        for i,p in zip(at,L): P[i]=p
    return told

def dead(t):                                                     # traits that leave a deviant with no fusion chance
    return any(x in t for x in('Chaos','Aberrant Progeny','Gravity Abyss','Lunar Oracle'))

NOW={'shop':None,'next':False}                                    # the vending machine that screenshots are being taken of
def overwrite(c,r,i,when):
    """Only one place gets what the recording shows. Everything else in the list stays as it is. -> what happened, in words"""
    if i=='storage':
        if not r['deviants']: raise ValueError('This recording does not show your large storage, so nothing was changed.')
        stay=[d for d in c['deviants'] if d.get('added')]; lost=keep_locks([d for d in c['deviants'] if not d.get('added')],r['deviants']); c.update(total=r['total'],gone=[],deviants=r['deviants']+stay)
        return [f"Large storage: {len(r['deviants'])} read, replacing what was there"]+([f"{lost} locked {'deviant was' if lost==1 else 'deviants were'} not found again. Check your locks"] if lost else [])+([] if r['total'] else ['The storage count (like 252/336) could not be read, so skipped slots cannot be checked'])
    p=next((p for p in c.get('places',[]) if p['id']==i),None)
    if not p: raise ValueError('That place is no longer in the list, so nothing was changed.')
    Q=[q for q in r['places'] if q['kind']==p['kind']]; of=lambda q:[d for d in r['extra'] if (d['at'][0],d['at'][3])==(q['kind'],q['no'])]
    if len(Q)>1: Q=[q for q in Q if find_place(c,q,of(q)) is p]       # more machines in one recording: only the one that looks like this one
    if len(Q)!=1: raise ValueError(f"This recording {'shows more than one vending machine, and it is not clear which one is' if Q or p['kind']=='shop' and any(q['kind']=='shop' for q in r['places']) else 'does not show'} {p['name']}, so nothing was changed.")
    return put_places(c,dict(r,extra=of(Q[0]),places=Q),'only',when,p)

def shown_place(c,q):
    P=c.setdefault('places',[]); p=None
    if P==[] and any(not d.get('added') for d in c['deviants']): new_place(c,'storage')
    if q['kind']!='shop' or q['name']: p=find_place(c,q,[])
    elif not NOW['next']:
        M=[p for p in P if p['kind']=='shop' and not p.get('own')]; p=next((p for p in M if p['id']==NOW['shop']),None)
        if not p or q['count'] is not None and p.get('count') not in(None,q['count']): p=next((p for p in M if q['count'] is None or p.get('count') in(None,q['count'])),None)
    p=p or new_place(c,q['kind'],q['name'],q['count'])
    if q['kind']=='shop': NOW.update(shop=p['id'],next=False)
    if q['count'] is not None: p['count']=q['count']
    return p['id']
def change_place(b):
    """Rename a place, or take it out of the list with everything in it."""
    with LOCK:
        c=load(); p=next((p for p in c.get('places',[]) if p['id']==b.get('id') and p['kind']!='storage'),None)
        if not p: raise ValueError('That place is no longer in the list.')
        if b.get('remove'): backup(); c['places'].remove(p); c['deviants']=[d for d in c['deviants'] if d.get('place')!=p['id']]
        else:
            n=' '.join(str(b.get('name') or '').split())[:40]
            if not n: raise ValueError('Type a name first.')
            if any(x is not p and x['name'].lower()==n.lower() for x in c['places']): raise ValueError('Another place already has that name.')
            p['name']=n
        store(c); return {'ok':1}

def add_picture(im):
    """Read one screenshot and put the deviant at the end of the place it is in, or at the bottom of the list when that is not known."""
    import picture
    if JOB['running']: raise ValueError('Wait until the recording has been read, then add screenshots.')
    with READ: picture.R.NICK=settings().get('names',{}); d=picture.read_picture(im,SHOTS)
    with LOCK:
        c=load(); at=d.pop('at',None); d['slot']=max([FIRST-1]+[x['slot'] for x in c['deviants']])+1
        if at: d['place']=shown_place(c,dict(kind=at[0],name=at[1],count=at[2]))
        d['when']=time.strftime('%Y-%m-%d %H:%M'); c['deviants'].append(d); store(c)
    return d
def to_picture(data):
    import numpy as np, cv2
    im=cv2.imdecode(np.frombuffer(data,np.uint8),1)
    if im is None: raise ValueError('That file is not a picture.')
    return im
def beep(good):
    import winsound; winsound.MessageBeep(0x40 if good else 0x10)
def wait_picture(who):
    """Waits for a new screenshot on the clipboard while the Add screenshots window is open. Nothing else on the clipboard is used."""
    from PIL import ImageGrab, Image
    import numpy as np
    seq=ctypes.windll.user32.GetClipboardSequenceNumber; end=time.time()+25
    while time.time()<end and WATCH['id']==who:
        n=seq()
        if n!=WATCH['seq']:
            WATCH['seq']=n; time.sleep(.15)
            try: g=ImageGrab.grabclipboard()
            except Exception: g=None                             # another program is still holding the clipboard
            if isinstance(g,Image.Image):
                try: d=add_picture(np.array(g.convert('RGB'))[:,:,::-1].copy()); beep(True); return {'deviant':d}
                except ValueError as e: beep(False); return {'error':str(e)}
                except Exception: log(); beep(False); return {'error':'That screenshot could not be read.'}
        time.sleep(.2)
    return {}

def decide(b):
    """Answer to the match warning: replace the old one, add this one also, or reject it."""
    with LOCK:
        c=load(); by={d['slot']:d for d in c['deviants']}; d=by.get(b.get('slot'))
        if not d or d['slot']<FIRST: raise ValueError('That deviant is no longer in the list.')
        a=b.get('action')
        if a=='add': d['kept']=True
        elif a=='reject': c['deviants'].remove(d)
        elif a=='replace':
            o=by.get(b.get('target'))
            if not o or o is d: raise ValueError('The old one is no longer in the list.')
            for t in d['traits']:                                # a level only one of them shows is kept
                for u in o['traits']:
                    if t['name']==u['name'] and t['level']=='X': t['level']=u['level']
            c['deviants'].remove(d); n={**d,**{k:o[k] for k in('slot','row','col','keep','when','kept','added','place') if k in o}}
            if o.get('linked') and 'linked unclear' in d['flags']: n['linked']=True; n['flags']=[f for f in d['flags'] if f!='linked unclear']
            if 'added' not in o: n.pop('added',None); n.pop('when',None)
            if 'place' not in o: n.pop('place',None)
            c['deviants'][c['deviants'].index(o)]=n
        else: raise ValueError('Unknown choice.')
        store(c); return {'ok':1}

def baby_from(b,typ):
    S=[str(b.get(k)) for k in('skill','activity')]
    if any(x not in list('12345') for x in S): raise ValueError('Choose its skill and activity ratings.')
    tr=[dict(name=str(t['name'])[:80],level=str(t['level'])[:1],raw=str(t['name']),end_seen=True) for t in b.get('traits',[]) if t.get('name')]
    return dict(species=str(b.get('species'))[:80],type=typ,skill=S[0],activity=S[1],fusion='Cannot be fused' if any(dead(t['name']) for t in tr) else '1',traits=tr)

def did(b):
    """A fusion was done in the game: spend both chances, take the fodder out, add the baby."""
    import fusion
    with LOCK:
        c=load(); by={d['slot']:d for d in c['deviants']}; S=settings(); its={i['id']:i for i in S['items']}; pa=[by.get(b.get('a')),by.get(b.get('b'))]; fo=b.get('fodder') or []
        if None in pa or pa[0] is pa[1] or any(f not in by and f not in its for f in fo): raise ValueError('Your list has changed since this plan was made. Press the button again for a new plan.')
        if any(x in by and by[x].get('keep') for x in(b.get('a'),b.get('b'),*fo)): raise ValueError('One of these deviants is locked. Unlock it first, or make a new plan.')
        if any(not str(p['fusion']).isdigit() or int(p['fusion'])<1 for p in pa): raise ValueError('One of these parents has no fusion chance left in your list.')
        if any(p.get('linked') for p in pa): raise ValueError('One of these parents is linked, so the game does not accept it. Make a new plan.')
        sp=str(b.get('species')); par=next((p for p in pa if fusion.base(p['species'])==sp),None)
        if not par: raise ValueError('The baby has to be one of the two parents\' species.')
        n=dict(row=0,col=0,slot=max([FIRST-1]+list(by))+1,added=True,kept=True,when=time.strftime('%Y-%m-%d %H:%M'),skipped=[],flags=[],checked=True,**baby_from(b,par['type']))
        if b.get('project'): n['for']=str(b['project'])[:12]
        backup(); record(pa[0],pa[1],[by[f] if f in by else its[f] for f in fo],n)
        for p in pa: p['fusion']=str(int(p['fusion'])-1)
        for f in fo:
            if f in by: c['deviants'].remove(by[f]); c.setdefault('gone',[]).extend([f] if f<FIRST else [])
            else: its[f]['count']=max(0,its[f]['count']-1)
        c['deviants'].append(n); store(c); keep_settings(S); return {'slot':n['slot']}

def change_pod(b):
    """What is in the player's pods. It is kept next to the list, never in it, so no fusion plan can use it. Only the button Replaced and add to
    fusion list puts one there. When something is not filled in yet nothing changes, and the page asks for it: {missing, which, draft}"""
    import pods, fusion
    with LOCK:
        c=load(); P=c.setdefault('pods',[]); by={d['slot']:d for d in c['deviants']}; do=b.get('do'); p=next((x for x in P if x['id']==b.get('id')),None)
        if b.get('id') and not p: raise ValueError('That deviant is no longer in your pods.')
        names={r['trait'] for r in fusion.ROWS}|{i['trait'] for i in settings()['items']}|{t['name'] for d in c['deviants']+P for t in d['traits']}
        def read(x,full):
            d,M=pods.check(x,c['deviants'],full)
            for t in d['traits']:
                if t['name'] not in names and t['name'].partition(' – ')[2] not in names: M.append(['traits',f"There is no trait called {t['name']}. Choose one from the list."])
            return d,M
        if do=='goal': c['podgoal']=pods.clean_goal(b.get('goal')); store(c); return {'ok':1}
        if do=='remove': backup(); P.remove(p); store(c); return {'ok':1}
        if do=='up':
            i=P.index(p)
            if i: P[i-1],P[i]=P[i],P[i-1]
            store(c); return {'ok':1}
        if do not in('save','replace') or do=='replace' and (not p or b.get('old') not in('drop','list')): raise ValueError('Unknown choice.')
        s=b.get('slot'); src=by.get(s) if s is not None else None
        if s is not None and not src: raise ValueError('That deviant is no longer in your list. Press Find replacements again.')
        if not src and not isinstance(b.get('pod'),dict): raise ValueError('Choose which deviant is in the pod now.')
        d,M=read(b['pod'] if isinstance(b.get('pod'),dict) else pods.to_pod(src),False)
        if M: return dict(missing=M,which='new',draft=d)
        o=None
        if do=='replace' and b['old']=='list':
            o,M=read(b['fill'] if isinstance(b.get('fill'),dict) else p,True)
            if M: return dict(missing=M,which='old',draft=o)
        if src or o: backup()
        if src: c['deviants'].remove(src); c.setdefault('gone',[]).extend([s] if s<FIRST else [])
        if o: c['deviants'].append(dict(row=0,col=0,slot=max([FIRST-1]+list(by))+1,added=True,kept=True,when=time.strftime('%Y-%m-%d %H:%M'),skipped=[],flags=[],checked=True,**{k:o[k] for k in('species','type','skill','activity','fusion')},linked=bool(o['linked']),traits=[dict(t,raw=t['name'],end_seen=True) for t in o['traits']]))
        if p: P[P.index(p)]={**d,'id':p['id']}
        else: P.append(pods.new(d))
        store(c); return {'ok':1}
def read_pod(im):
    """Reads a screenshot for the pod window. Nothing is saved until the player presses Save."""
    import picture, pods
    if JOB['running']: raise ValueError('Wait until the recording has been read, then use a screenshot.')
    with READ: picture.R.NICK=settings().get('names',{}); d=picture.read_picture(im)
    f=d['flags']; d=pods.to_pod(d)
    if 'linked unclear' in f: d['linked']=None
    for k,w in(('skill','skill rating'),('activity','activity rating'),('fusion','fusion chances')):
        if w+' unclear' in f: d[k]=''
    return dict(draft=d,missing=pods.check(d,[])[1],flags=[x for x in f if not x.endswith('unclear') or x=='species unclear'])

def simulate(b):
    """Chances for any made-up or owned mix. Changes nothing."""
    import fusion
    by={d['slot']:d for d in load()['deviants']}; S=settings(); its={i['id']:i for i in S['items']}
    def one(v):
        if isinstance(v,dict): r=next((x for x in fusion.SPECIES if x[0]==v.get('species')),None); return {**baby_from(v,r[1] if r else 'Territory'),'slot':0}
        d=by.get(v)
        if not d: raise ValueError('Choose both parents first.')
        return d
    a,p=one(b.get('a')),one(b.get('b'))
    return fusion.detail(a,p,[fusion.item_fact(its[f]) if isinstance(f,str) and f in its else fusion.fact(one(f)) for f in b.get('fodder',[])[:3]],S['bad'])

def start_update():
    """Downloads the update, then closes this program so the setup file can replace it."""
    import update
    if not getattr(sys,'frozen',False): raise ValueError('This copy runs from the code, so it cannot update itself.')
    if JOB['running']: raise ValueError('Wait until the recording has been read, then update.')
    if update.STATE['busy']: return {'ok':1}
    update.STATE.update(busy=True,pct=0,error='',ready=False)
    def work():
        try:
            f=update.download()
            if JOB['running']: raise ValueError('A recording is being read. Update when it is done.')
            update.hand_over(f); update.STATE.update(pct=100,ready=True); time.sleep(1.5)
            import webview; webview.windows[0].destroy()
        except ValueError as e: update.STATE.update(busy=False,ready=False,error=str(e))
        except Exception: log(); update.STATE.update(busy=False,ready=False,error='The update could not be started. Nothing was changed.')
    threading.Thread(target=work,daemon=True).start(); return {'ok':1}
def share_name(v): import share; return share.s(v,40)
def backups():
    p=os.path.join(DATA,'backups'); r=[]
    for f in sorted(os.listdir(p) if os.path.isdir(p) else [],reverse=True):
        if re.fullmatch(r'catalog [\d -]+\.json',f):
            try: r.append(dict(file=f,count=len(json.load(open(os.path.join(p,f),encoding='utf8'))['deviants'])))
            except (ValueError,KeyError,OSError): pass
    return r

def log():
    try:
        os.makedirs(DATA,exist_ok=True)
        with open(os.path.join(DATA,'errors.txt'),'a',encoding='utf8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S\n')+traceback.format_exc()+'\n')
    except OSError: pass

def scan(path,mode,place=None):
    import reader
    try:
        os.makedirs(SHOTS,exist_ok=True)
        def prog(p,m): JOB.update(pct=round(p*100),msg=m)
        reader.NICK=settings().get('names',{}); r=reader.read_video(path,prog,SHOTS,load()['deviants'] if mode=='add' else None)
        if not r['deviants'] and not r['extra']: raise ValueError('No deviant popups were found in this recording. Was the popup of each deviant fully visible?')
        with LOCK:
            backup(); c=load(); note=''; only=not r['deviants']; when=time.strftime('%Y-%m-%d %H:%M'); lost=0
            if mode=='only': told=overwrite(c,r,place,when); c['source']=c['source']+[os.path.basename(path)]
            elif only: c['source']=c['source']+[os.path.basename(path)]   # the large storage was not shown, so it stays as it is
            elif mode=='add' and c['deviants']:
                if r['total'] and c['total'] and r['total']!=c['total']:
                    raise ValueError(f"Storage held {c['total']} deviants in the saved list but {r['total']} in this recording, so the slots no longer line up. Use Read a full recording instead.")
                by={d['slot']:d for d in c['deviants']}
                for d in r['deviants']:
                    o=by.get(d['slot'])
                    if o and 'storage position unclear' in d['flags'] and not reader.same(o,d): continue   # a guess never replaces what was read clearly
                    by[d['slot']]=d if not o else o if o.get('checked') else reader.merge(o,d)
                    if o and o.get('checked') and d.get('linked') and 'linked' not in o: o['linked']=True
                c['deviants']=[by[k] for k in sorted(by)]; c['total']=c['total'] or r['total']; c['source'].append(os.path.basename(path))
            else:                                                # a full recording of the storage; inventories and vending machines it did not show are kept
                stay=[d for d in c['deviants'] if d.get('place')]; lost=keep_locks([d for d in c['deviants'] if not d.get('place')],r['deviants'])
                c={'total':r['total'],'deviants':r['deviants']+stay,'source':[os.path.basename(path)],'note':'','gone':[],'places':c.get('places',[]),**{k:c[k] for k in('pods','podgoal') if k in c}}
                if lost: note=f"{lost} locked {'deviant was' if lost==1 else 'deviants were'} not found again in this recording. Check your locks. "
            if mode!='only': told=put_places(c,r,mode,when)
            if r['unplaced']: told.append(f"{r['unplaced']} {'popup was' if r['unplaced']==1 else 'popups were'} skipped, because no highlighted square was seen")
            if not c['total'] and not only and mode!='only': note='The storage count (like 252/336) could not be read, so skipped slots cannot be checked. '+note
            c['note']=(''.join(t+'. ' for t in told if r['extra'] or mode=='only')+note).strip(); store(c)
        JOB.update(running=False,pct=100,msg=f"Read {len(r['deviants'])+len(r['extra'])} deviants in {r['seconds']:.0f} seconds",done=time.time())
    except Exception as e:
        log(); JOB.update(running=False,error=str(e) or type(e).__name__)

def dialog(kind,**k):
    import webview
    r=webview.windows[0].create_file_dialog(kind,**k)
    return (r if isinstance(r,str) else r[0]) if r else ''

ThreadingHTTPServer.allow_reuse_address=False
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def out(self,b,ct='application/json',code=200,extra=()):
        if not isinstance(b,bytes): b=json.dumps(b,ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type',ct); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store')
        for k,v in extra: self.send_header(k,v)
        self.end_headers(); self.wfile.write(b)
    def local(self): return self.headers.get('Host','').split(':')[0] in('127.0.0.1','localhost')
    def do_GET(self):
        p=urlparse(self.path).path
        if not self.local(): return self.out({},code=403)
        if p=='/': return self.out(open(os.path.join(HERE,'page.html'),encoding='utf8').read().replace('__TOKEN__',TOKEN).encode(),'text/html; charset=utf-8')
        if p=='/api/catalog':
            with LOCK: c=load()
            import fusion
            T=fusion.ROWS; S=settings(); c['levels']={r['trait']:int(r['highest_level_known']) for r in T if r['highest_level_known']}; c['known']=sorted({r['trait'] for r in T if not r['category'].startswith('Ignored')})
            names={t['name'] for d in c['deviants'] for t in d['traits']}|set(c['known'])|{i['trait'] for i in S['items']}
            fr=friends(); me=S['name'] or 'Me'; H=all_history(S,fr)
            for x in fr:
                for t in x['parts'].get('traits',[]):
                    if t['trait'] not in names: names.add(t['trait']); c['known'].append(t['trait'])
                for d in x['parts'].get('deviants',{}).get('list',[]): names|={t['name'] for t in d['traits']}
            import share, news
            c.update(news=news.since(S['seen']),name=S['name'],skip=S.get('skip',[]),friends=[dict(uid=x['uid'],name=x['name'],when=x['when'],total=x['parts'].get('deviants',{}).get('total',0),deviants=x['parts'].get('deviants',{}).get('list',[]),items=x['parts'].get('items',[]),has=list(x['parts']),trust=x['uid'] in S.get('trust',[]),fusions=len(x['parts'].get('history',[]))) for x in fr],history=H,chances=share.chances([e for e in H if e['counts']]),version=VERSION,mode=S.get('mode') or ('advanced' if c['deviants'] else 'simple'))
            c.update(species=[s for s,_ in fusion.SPECIES],bad=S['bad'],items=S['items'],traitslot={n:fusion.slot_of(n) for n in names},first=FIRST)
            import ranks
            R=ranked(S); sp=sorted({fusion.base(n) for n in {x for x,_ in fusion.SPECIES}|{k[2:] for k in ranks.START if k[:2]=='s|'}|{d['species'] for d in c['deviants']}|{d['species'] for f in c['friends'] for d in f['deviants']}})
            c.update(scale=ranks.SCALE,changed=list(S.get('ranks',{}))+['t|'+n for n in S.get('points',{})],points={n:R.card(n) for n in names},ranks={**{'s|'+n:ranks.SCALE[R.species(n)] for n in sp},**{'t|'+n:ranks.SCALE[R.trait(n)] for n in names},**{'i|'+i['name']:ranks.SCALE[R.item(i)] for i in S['items']+[i for f in c['friends'] for i in f['items']]}})
            import targets, pods
            c['pods'],c['podgoal']=pods.view(c,S['bad'])
            c['hints']=targets.hints(c['deviants'],S['items'],R,{d['slot']:R.deviant(d,S['bad']) for d in c['deviants']}) if c['deviants'] else []
            for d in c['deviants']+[d for f in c['friends'] for d in f['deviants']]: d['grade']=R.deviant(d,S['bad']); d['score'],d['why']=R.score(d,S['bad'],True); d['use']=ranks.use(d)
            import prices
            c['prices']=prices.summary(all_prices(S,fr)); c['sptype']={**{fusion.base(F_['species']):F_['type'] for F_ in c['deviants'] if F_['type'] in fusion.TYPES},**{n:t for n,t in fusion.SPECIES if n not in fusion.VARIANT}}; c['variant']=fusion.VARIANT
            import targets
            G={d['slot']:d['grade'] for d in c['deviants']}; L=[d for d in c['deviants'] if not any(t['level']=='X' for t in d['traits'])]; c['targets']=[]
            for b in S.get('targets',[]):
                import groups
                if b.get('kind')=='group':
                    try: c['targets'].append(groups.view(b,L,S['bad']))
                    except ValueError: pass
                    continue
                try: g=targets.project(b,L,S['items'],G); c['targets'].append({**g,**targets.progress(g,L,S['items'],G)})
                except ValueError: log()
            c['needs']=targets.overview([q for g in c['targets'] for q in (groups.parts(g,L,S['items'],G) if g['kind']=='group' else [g])],L,S['items'],G) if c['targets'] else []
            return self.out(c)
        if p=='/api/planning': return self.out(PLAN)
        if p=='/api/backups': return self.out(backups())
        if p=='/api/updating': import update; return self.out(update.STATE)
        if p=='/api/status': return self.out(JOB)
        if p.startswith('/shots/'):
            f=os.path.join(SHOTS,os.path.basename(p))
            if os.path.isfile(f): return self.out(open(f,'rb').read(),'image/jpeg')
        self.out({},code=404)
    def do_POST(self):
        if not self.local() or self.headers.get('X-Token')!=TOKEN: return self.out({'error':'Reload the page and try again.'},code=403)
        try: b=json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        except ValueError: return self.out({'error':'Bad request'},code=400)
        if self.path=='/api/pick':
            import webview
            return self.out({'path':dialog(webview.FileDialog.OPEN,file_types=('Recordings (*.mp4;*.mkv;*.mov;*.flv;*.ts)','All files (*.*)'))})
        if self.path=='/api/scan':
            f=(b.get('path') or '').strip().strip('"')
            if not os.path.isfile(f): return self.out({'error':'That recording could not be found.'},code=400)
            with LOCK:
                if JOB['running']: return self.out({'error':'Already reading a recording.'},code=409)
                JOB.update(running=True,pct=0,msg='Starting',error='',done=0)
            threading.Thread(target=scan,args=(f,b.get('mode'),b.get('place')),daemon=True).start(); return self.out({'ok':1})
        try:
            if self.path=='/api/picture': return self.out({'deviant':add_picture(to_picture(base64.b64decode(b.get('data') or '')))})
            if self.path=='/api/watch':
                if b.get('start'):
                    NOW.update(shop=None,next=False)
                    WATCH.update(id=str(b.get('id')),seq=ctypes.windll.user32.GetClipboardSequenceNumber())
                    def warm():
                        import picture, numpy as np
                        with READ: picture.R.ocr(np.zeros((48,160,3),np.uint8))
                    threading.Thread(target=warm,daemon=True).start(); return self.out({})
                return self.out(wait_picture(str(b.get('id'))))
            if self.path=='/api/place': return self.out(change_place(b))
            if self.path=='/api/nextshop': NOW['next']=True; return self.out({'ok':1})
            if self.path=='/api/unwatch': WATCH['id']=''; return self.out({})
            if self.path=='/api/did': return self.out(did(b))
            if self.path=='/api/pod': return self.out(change_pod(b))
            if self.path=='/api/podread': return self.out(read_pod(to_picture(base64.b64decode(b.get('data') or ''))))
            if self.path=='/api/simulate': return self.out(simulate(b))
            if self.path=='/api/price':
                import prices
                p=prices.clean({**b,'id':'','when':time.strftime('%Y-%m-%d %H:%M')})
                if not p: raise ValueError('Fill in a price above 0, using numbers only.')
                with LOCK: keep_prices([p]+my_prices())
                return self.out({'ok':1})
            if self.path=='/api/unprice':
                with LOCK: keep_prices([p for p in my_prices() if p['id']!=b.get('id')])
                return self.out({'ok':1})
            if self.path=='/api/forget':
                with LOCK:                                       # remembered, so a copy that ships with the program does not bring it back
                    keep_history([e for e in history() if e['id']!=b.get('id')]); S=settings(); S['forgot']=(S.get('forgot',[])+[str(b.get('id'))[:40]])[-5000:]; keep_settings(S)
                return self.out({'ok':1})
            if self.path=='/api/share': return self.out(export(b))
            if self.path=='/api/import': return self.out(bring_in())
            if self.path=='/api/unfriend':
                u=re.sub(r'[^0-9a-f]','',str(b.get('uid'))); p=os.path.join(FRIENDS,u+'.json')
                if u and os.path.isfile(p): os.remove(p)
                with LOCK:
                    S=settings()
                    if u in S.get('trust',[]): S['trust'].remove(u); keep_settings(S)
                return self.out({'ok':1})
            if self.path=='/api/seen':                           # the notes after an update were closed
                with LOCK: S=settings(); S['seen']=VERSION; keep_settings(S)
                return self.out({'ok':1})
            if self.path=='/api/update/check': import update; return self.out(update.check())
            if self.path=='/api/update/go': return self.out(start_update())
            if self.path=='/api/decide': return self.out(decide(b))
            if self.path in('/api/remove','/api/keep'):
                with LOCK:
                    c=load(); d=next((d for d in c['deviants'] if d['slot']==b.get('slot')),None)
                    if not d: raise ValueError('That deviant is no longer in the list.')
                    if self.path=='/api/keep' and 'linked' in b: d['linked']=bool(b['linked']); d['link_set']=True
                    elif self.path=='/api/keep': d['keep']=bool(b.get('on'))
                    else: backup(); c['deviants'].remove(d); c.setdefault('gone',[]).extend([d['slot']] if d['slot']<FIRST else [])
                    store(c); return self.out({'ok':1})
            if self.path=='/api/backup':
                with LOCK: backup()
                return self.out(backups())
            if self.path=='/api/restore':
                f=os.path.basename(str(b.get('file'))); p=os.path.join(DATA,'backups',f)
                if not re.fullmatch(r'catalog [\d -]+\.json',f) or not os.path.isfile(p): raise ValueError('That backup could not be found.')
                with LOCK: c=json.load(open(p,encoding='utf8')); o=load(); backup(); store({**{k:o[k] for k in('pods','podgoal') if k in o},**c})      # a backup from before the pods keeps the pods of now
                return self.out({'ok':1})
            if self.path=='/api/settings':
                with LOCK:
                    S=settings()
                    if 'name' in b: S['name']=share_name(b['name'])
                    if 'targets' in b:
                        import targets
                        c=load()['deviants']; import groups; S['targets']=[groups.clean(x,c) for x in b['targets'][:30] if x.get('kind')=='group']; S['targets']+=[{**{k:g[k] for k in('id','kind','species','skill','activity','count')},'traits':g['traits'] if g['kind']=='custom' else []} for g in (targets.project(x,c,S['items'],{}) for x in b['targets'][:30] if x.get('kind')!='group')]; at={str(x.get('id')):n for n,x in enumerate(b['targets'])}; S['targets'].sort(key=lambda x:at.get(x['id'],99))
                    if 'rank' in b:
                        import ranks
                        R=S.setdefault('ranks',{})
                        for k,v in list(b['rank'].items())[:50]:
                            if v in ranks.SCALE and (v!='X' or str(k)[:2]=='s|'): R[str(k)[:100]]=v
                            else: R.pop(str(k),None)
                    if 'points' in b:
                        for k,v in list(b['points'].items())[:50]:
                            try: S.setdefault('points',{})[str(k)[:100]]=max(-100,min(100,int(v)))
                            except (ValueError,TypeError,OverflowError): S.setdefault('points',{}).pop(str(k),None)
                    if 'bad' in b: S['bad']=[str(x) for x in b['bad']]
                    if b.get('mode') in('simple','advanced'): S['mode']=b['mode']
                    if 'trust' in b:
                        u=re.sub(r'[^0-9a-f]','',str(b['trust'])); L=[x for x in S.get('trust',[]) if x!=u]; S['trust']=L+([u] if b.get('on') and u else [])
                    if 'skip' in b: S['skip']=[str(x)[:100] for x in b['skip'][:300]]
                    if 'items' in b: S['items']=[dict(id=str(i['id']),kind=i['kind'] if i['kind'] in('animal','item','mutagen') else 'item',name=str(i['name'])[:80],trait=str(i['trait'])[:80],count=max(0,min(999,int(i['count']))),hard=i.get('hard') if i.get('hard') in('Easy','Medium','Hard','Very hard') else '',where=str(i.get('where') or '')[:300]) for i in b['items'] if str(i['name']).strip() and str(i['trait']).strip()]
                    keep_settings(S); return self.out({'ok':1})
            if self.path=='/api/ideas':
                import targets
                with LOCK: L=load()['deviants']; S=settings()
                L=[d for d in L if not any(t['level']=='X' for t in d['traits'])]; R=ranked(S); G={d['slot']:R.deviant(d,S['bad']) for d in L}; G.update({i['id']:R.item(i) for i in S['items']})
                return self.out({'ideas':targets.ideas(L,S['items'],S['bad'],G,R)})
            if self.path in('/api/suggest','/api/plan'):
                import fusion, ranks
                with LOCK: L=load()['deviants']; S=settings()
                L=[d for d in L if not any(t['level']=='X' for t in d['traits'])]        # an unknown level cannot be matched
                skip={str(x) for x in b['skip']} if (b.get('more') or b.get('copy')) and isinstance(b.get('skip'),list) else set()
                for d in L:                                       # species left out of this plan count as locked: never fodder, never a parent
                    if fusion.base(d['species']) in skip and not (b.get('more') and fusion.base(d['species'])==b.get('species')): d['keep']=True
                R=ranked(S); G={d['slot']:R.deviant(d,S['bad']) for d in L}; by={d['slot']:d for d in L}; its={i['id']:i for i in S['items']}; G.update({k:R.item(i) for k,i in its.items()})      # so the planners know which items are rare
                if self.path=='/api/plan': 
                    PLAN['pct']=0; no=b.get('no') if isinstance(b.get('no'),dict) else {}; tell=lambda p:PLAN.update(pct=round(p*100)); t=None
                    if b.get('pods'):
                        import pods
                        with LOCK: c=load()
                        r=pods.plan(c.get('pods',[]),c.get('podgoal'),L,S['items'],S['bad'],G,R,tell,no)
                    elif b.get('project'):
                        import targets
                        q=next((x for x in S.get('targets',[]) if x.get('id')==b['project']),None)
                        if not q: raise ValueError('That project is no longer there.')
                        if q.get('kind')=='group':
                            import groups
                            r=groups.plan(q,L,S['items'],S['bad'],G,tell,no,history())
                            for s in r['steps']:
                                if s.get('more'): s['baby_rank']=ranks.SCALE[R.baby(s,S['bad'])]
                                else: R.trade(s,by,its,S['bad'])
                            return self.out(r)
                        t=targets.project(q,L,S['items'],G); r=dict(steps=[],shop=[],wanted=[],left=[],lines=[],species=t['species'],chain=True,total=0,have=0)
                        try:
                            if t['left']: r=targets.bis_plan(t,L,S['items'],S['bad'],G,tell,t['left'],no) if t['kind']=='best' else fusion.plan(L,S['items'],S['bad'],t['species'],tell,G,None if t['kind']=='any' else t,t['left'],no)
                        except ValueError as e: r['problem']=str(e)
                        r['project']=t['id']
                        if t['kind']=='best' and t['left']: r['lacking']=targets.lacking(t,L,S['items'],G,r)
                    elif b.get('best'):
                        import targets
                        t=targets.make(dict(species=b.get('species'),kind='best'),L,S['items'],G); r=dict(steps=[],shop=[],wanted=[],left=[],lines=[],species=t['species'],chain=True,total=0,have=0)
                        try: r=targets.bis_plan(t,L,S['items'],S['bad'],G,tell,1,no)
                        except ValueError as e: r['problem']=str(e)
                        r['bis']=[' or '.join(fusion.text(k) for k in z) for z in fusion.top_for(t['species'],t['type'])]; r['lacking']=targets.lacking(t,L,S['items'],G,r)
                    elif b.get('more'):
                        import targets
                        r=targets.more(L,S['items'],b.get('species') or '',S['bad'],G,R,fusion.num(b.get('count')) or 1,no,bool(b.get('same')))
                    elif b.get('copy'):
                        import targets
                        goal=targets.copy_goal(L,S['items'],G,R,S['bad'])
                        if b.get('ask'): return self.out(goal)
                        r=fusion.copies(L,S['bad'],G,R,fusion.num(b.get('count')) or goal['n'] or 10,no,{str(k):fusion.num(v) for k,v in b['first'].items()} if isinstance(b.get('first'),dict) else goal['first']); r['goal']=goal
                    else: r=fusion.plan(L,S['items'],S['bad'],b.get('species') or '',tell,G,no=no)
                    steps=r['steps']
                else: r={'results':fusion.suggest(L,S['items'],b,S['bad'],grade=G)}; steps=r['results']
                for s in steps:
                    if b.get('copy') or b.get('more'): s['baby_rank']=ranks.SCALE[R.baby(s,S['bad'])]            # a cheap or uncertain baby is the point here
                    else: R.trade(s,by,its,S['bad'])
                return self.out(r)
        except ValueError as e: return self.out({'error':str(e)},code=400)
        except Exception: log(); return self.out({'error':'Something went wrong. The details are in errors.txt in the data folder.'},code=500)
        if self.path=='/api/save':
            with LOCK:
                c=load()
                for d in c['deviants']:
                    if d['slot']==b.get('slot'):
                        if b.get('species') and str(b['species']).strip()!=d['species']:      # another species can be another type
                            import fusion
                            s=str(b['species']).strip(); t=next((t for n,t in fusion.SPECIES if n==s),None) or next((t for n,t in fusion.SPECIES if n==fusion.base(s)),None)
                            if not t: raise ValueError(f'{s} is not a deviant the program knows. Choose one from the list.')
                            d['type']=t; old=re.sub(r'[^a-z0-9]','',d['species'].partition(' – ')[0].lower())
                            if len(old)>3 and not any(re.sub(r'[^a-z0-9]','',n.lower())==old for n in {x for x,_ in fusion.SPECIES}|set(fusion.VARIANT)|{fusion.base(x) for x,_ in fusion.SPECIES}|{'Gentleman Rabbit'}):
                                S=settings(); S.setdefault('names',{})[old]=s; keep_settings(S)      # a renamed deviant: next time it is read as what it really is
                        for k in('species','type','skill','activity','fusion'):
                            if k in b: d[k]=str(b[k]).strip()
                        if 'linked' in b: d['linked']=bool(b['linked']); d['link_set']=True
                        if 'traits' in b: d['traits']=[{**next((o for o in d['traits'] if o['name']==t['name']),{}),'name':str(t['name']).strip(),'level':str(t['level']).strip().upper()} for t in b['traits'] if str(t['name']).strip()]
                        d['flags']=[]; d['checked']=True; store(c); return self.out(d)
            return self.out({'error':'That slot is not in the list.'},code=404)
        self.out({},code=404)

def main():
    u=ctypes.windll.user32; k=ctypes.WinDLL('kernel32',use_last_error=True)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('DeviantMaster')
    keep=k.CreateMutexW(None,False,'DeviantMasterRunning')
    if ctypes.get_last_error()==183:                              # already open: bring that window forward
        u.FindWindowW.restype=ctypes.c_void_p; h=u.FindWindowW(None,'Deviant Master')
        if h: u.ShowWindow(ctypes.c_void_p(h),9); u.SetForegroundWindow(ctypes.c_void_p(h))
        return
    import webview, update
    threading.Thread(target=update.clean,daemon=True).start()
    s=ThreadingHTTPServer(('127.0.0.1',0),H); s.daemon_threads=True   # Windows hands out a free address, so nothing can clash
    threading.Thread(target=s.serve_forever,daemon=True).start()
    a=sys.argv[1:]; go=''                                        # "Deviant Master.exe" --duplicate "Paper Doll" [--count 3] [--same] opens straight on that plan
    if '--duplicate' in a[:-1]:
        from urllib.parse import urlencode
        n=a[a.index('--count')+1] if '--count' in a[:-1] else '1'; go='#'+urlencode({'duplicate':a[a.index('--duplicate')+1],'count':n,'same':int('--same' in a)})
    w=webview.create_window('Deviant Master',f'http://127.0.0.1:{s.server_port}/{go}',width=1280,height=860,min_size=(720,520))
    w.events.closing+=lambda: not JOB['running'] or w.create_confirmation_dialog('Deviant Master','A recording is still being read. Close anyway?')
    webview.start(icon=os.path.join(HERE,'icon.ico'))
    for c in multiprocessing.active_children(): c.terminate()
    os._exit(0)

if __name__=='__main__':
    multiprocessing.freeze_support()
    if '--uninstall' in sys.argv: import uninstall; uninstall.run('--quiet' in sys.argv); sys.exit(0)
    try: main()
    except Exception as e:
        log(); ctypes.windll.user32.MessageBoxW(None,f'Deviant Master could not start.\n\n{e}','Deviant Master',16)
