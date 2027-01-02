"""Targets: the exact deviant the player wants, what they already have towards it, and the traits to aim for."""
import itertools, math, uuid
import fusion as F
NAMES=('General trait','Type trait','Deviated trait')
def usable(d,G): return not d.get('keep') and bool(F.can_parent(d) or F.can_fodder(d) and G.get(d['slot'],0)<F.GUARD and F.own_score(d,F.BAD)<45)
def fits(t,n,l): return (t['name'] if t['name']==n else t['name'].partition(' – ')[0])==n and (not l or t['level']==l)
def count(L,items,n,l,G):
    """How many carriers of a trait are owned, and how many a plan may use. Items only give traits without a level."""
    own=[d for d in L if any(fits(t,n,l) for t in d['traits'])]; it=0 if l else sum(F.num(i['count']) for i in items if i['trait']==n)
    return len(own)+it,sum(usable(d,G) for d in own)+it
def type_of(sp,L):
    return next((t for s,t in F.SPECIES if s==sp),None) or next((d['type'] for d in L if F.base(d['species'])==sp and d['type'] in F.TYPES),None)
def make(b,L,items,G):
    """Checks what was asked for and fills in best in slot: 5/5, and in each slot the best trait there are most of."""
    sp=str(b.get('species') or ''); ty=type_of(sp,L)
    if not ty: raise ValueError('Choose a deviant first.')
    if b.get('kind')=='best':
        tr=[]
        for o in F.top_for(sp,ty):
            if not o: tr.append(None); continue
            n=[count(L,items,x,l,G) for x,l in o]; k=max(range(len(o)),key=lambda i:(n[i][1],n[i][0],-i)); tr.append(tuple(o[k]))
        return dict(kind='best',species=sp,type=ty,skill=5,activity=5,traits=tr)
    tr=[]
    for i,t in enumerate((list(b.get('traits') or [])+[None]*3)[:3]):
        if not t: tr.append(None); continue
        n,l=str(t[0])[:80],str(t[1])[:1]; s=F.slot_of(n)
        if s!=('general',ty,'deviated')[i]: raise ValueError(f'{n} does not fit in that slot of {sp}.')
        tr.append((n,l))
    v=[max(1,min(5,F.num(b.get(k)))) for k in('skill','activity')]
    return dict(kind='custom',species=sp,type=ty,skill=v[0],activity=v[1],traits=tr)
def carrier(i,t,ty,items):
    """What brings a trait as fodder: an animal, item or mutagen when one gives it, otherwise a deviant."""
    it=next((x for x in items if x['trait']==t[0] and not t[1]),None)
    if it: return ('item',it['name']),F.item_fact({**it,'id':0})
    return ('fodder',*t),dict(sp='-',type=ty,general=(t,) if i==0 else (),typed=((t,ty),) if i==1 else (),deviated=(t,) if i==2 else (),item=False)
def recipe(g,items):
    """The best single fusion for a target when everything is on hand: two parents of the species, each with at most one of the
    wanted traits, and up to three fodder. -> chance, traits on the parents, fodder"""
    ty=g['type']; T=[tuple(t) if t else None for t in g['traits']]; clean=(('clean',),dict(sp='-',type=ty,general=(),typed=(),deviated=(),item=False)); opts=[clean]+[carrier(i,t,ty,items) for i,t in enumerate(T) if t]
    par=lambda i:dict(sp=g['species'],type=ty,general=(T[0],) if i==0 else (),typed=((T[1],ty),) if i==1 else (),deviated=(),item=False)
    rate=sum(F.skill(g['skill'],g['skill'])[0][g['skill']:])*sum(F.activity(g['activity'],g['activity'])[g['activity']:]); top=(0,0,(),())
    for pa in itertools.combinations_with_replacement([None]+[i for i in(0,1) if T[i]],2):
        for m in range(4):
            for fo in itertools.combinations_with_replacement(opts,m):
                p=rate
                for i,z in enumerate(F.slots(par(pa[0]),par(pa[1]),tuple(f for _,f in fo),ty,g['species'])):
                    if T[i]: p*=sum(q for k,q in z.items() if k==T[i])
                if p>top[0]+1e-9: top=(p,m,pa,tuple(k for k,_ in fo))
    return top[0],[T[i] for i in top[2] if i is not None],list(top[3])
def needs(g,left,items):
    """Everything it takes to make this many, as {thing: amount}. Every baby has a fusion chance of its own, so babies are parents
    for the next ones and about one parent per fusion has to come from somewhere else."""
    if left<=0: return {},0,0
    p,on,fo=recipe(g,items)
    if p<=0: return {},0,0
    n=math.ceil(left/p-1e-9); N={('parent',g['species'],g['skill'],g['activity']):n+1}
    for t in on: k=('ptrait',g['species'],*t); N[k]=N.get(k,0)+math.ceil((n+1)/2)
    for k in fo: N[k]=N.get(k,0)+n
    return N,p,n
def label(k):
    if k[0]=='parent': return f'{k[1]} {k[2]}/{k[3]} with a fusion chance'
    if k[0]=='ptrait': return f'{k[1]} with a fusion chance and {F.text(k[2:])}'
    if k[0]=='fodder': return f'Fodder with {F.text(k[1:])}'
    return 'Fodder with no traits' if k[0]=='clean' else k[1]
def stock(k,L,items,G):
    par=lambda d:F.base(d['species'])==k[1] and bool(F.can_parent(d)) and not d.get('keep')
    if k[0]=='parent': return sum(par(d) and F.num(d['skill'])>=k[2] and F.num(d['activity'])>=k[3] for d in L)
    if k[0]=='ptrait': return sum(par(d) and any(fits(t,*k[2:]) for t in d['traits']) for d in L)
    if k[0]=='item': return sum(F.num(i['count']) for i in items if i['name']==k[1])
    fod=[d for d in L if usable(d,G) and not F.can_parent(d)]
    return sum(not d['traits'] for d in fod) if k[0]=='clean' else sum(any(fits(t,*k[1:]) for t in d['traits']) for d in fod)
def overview(projects,L,items,G):
    """What all projects together need. -> [{what, total, have, get, each:[[project, amount]]}]"""
    A={}
    for g in projects:
        N,g['chance'],g['tries']=needs(g,g['left'],items)
        for k,n in N.items(): A.setdefault(k,[]).append([g['id'],n])
    out=[]
    for k,e in A.items():
        t=sum(n for _,n in e); h=stock(k,L,items,G); out.append(dict(what=label(k),kind=k[0],name=k[1] if k[0]=='item' else '',total=t,have=h,get=max(0,t-h),each=e))
    return sorted(out,key=lambda x:(['parent','ptrait','fodder','item','clean'].index(x['kind']),x['what']))
def project(b,L,items,G):
    """A saved goal with how many are wanted and how many are there."""
    g=make({**b,'kind':'best'} if b.get('kind')=='any' else b,L,items,G); s=F.aims(g)[3]; g['kind']=b.get('kind') if b.get('kind') in('best','any') else 'custom'
    g['id']=str(b.get('id') or uuid.uuid4().hex[:8])[:12]; g['count']=max(1,min(999,F.num(b.get('count') or 1)))
    sp=[d for d in L if F.base(d['species'])==g['species']]; g['made']=sum(d.get('for')==g['id'] for d in sp) if g['kind']=='any' else sum(s(d,())>=99 for d in sp); g['left']=max(0,g['count']-g['made']); return g
def progress(g,L,items,G):
    """The pieces of a target, and which of them are in the list now."""
    sp=[d for d in L if F.base(d['species'])==g['species']]; ch=[d for d in sp if F.can_parent(d) and not d.get('keep')]; P=[]
    P.append(dict(what=f"{g['species']} with a fusion chance",own=len(sp),use=len(ch)))
    for k in('skill','activity'):
        if g[k]>1: q=[d for d in L if F.num(d[k])>=g[k]]; P.append(dict(what=f"Parent with {k} {g[k]}"+('' if g[k]==5 else ' or more'),own=len(q),use=sum(bool(F.can_parent(d)) and not d.get('keep') for d in q)))
    for i,t in enumerate(g['traits']):
        if t: a,u=count(L,items,*t,G); P.append(dict(what=F.text(tuple(t)),own=a,use=u,slot=NAMES[i]))
    s=F.aims(g)[3]; near=max(sp,key=lambda d:s(d,()),default=None)
    return dict(pieces=P,ready=sum(p['use']>0 for p in P),near=near['slot'] if near else None,near_score=s(near,()) if near else 0)
def bis_plan(g,L,items,bad,G,tell=lambda p:None,need=1,no=None):
    """A line towards best in slot. Any trait listed for a slot will do; when that line stops short, going for one trait per slot sometimes gets there."""
    r=F.plan(L,items,bad,g['species'],tell,G,g,need,no)
    if r['lines'] and not r['lines'][0]['full'] and not lacking(g,L,items,G):
        q=F.plan(L,items,bad,g['species'],tell,G,{**g,'exact':True},need,no)
        if q['lines'] and q['lines'][0]['score']>r['lines'][0]['score']+.01: return q
    return r
def lacking(g,L,items,G,r=None):
    """What keeps a best in slot deviant from being made now. -> [[what, why, where it comes from]]"""
    sp,ty=g['species'],g['type']; par=[d for d in L if F.can_parent(d) and not d.get('keep')]; mine=[d for d in par if F.base(d['species'])==sp]; out=[]; src={t:n for n,t in F.ITEMS}
    if not mine: out.append([f'{sp} with a fusion chance','','']) 
    if len(par)<2: out.append(['Two deviants with a fusion chance',f'you have {len(par)}',''])
    for k in('skill','activity'):
        if not any(F.num(d[k])>=5 for d in par): out.append([f'A parent with {k} 5',f'the highest with a fusion chance is {max([F.num(d[k]) for d in par] or [0])}',''])
    for i,o in enumerate(F.top_for(sp,ty)):
        if not o: continue
        n=[count(L,items,w,l,G) for w,l in o]; own=[d for d in L if F.base(d['species'])==sp and any(F.own_best(sp,t['name']) and ('general',ty,'deviated')[i]==(F.slot_of(t['name']) or 'general') for t in d['traits'])]
        if any(u for _,u in n) or any(usable(d,G) for d in own): continue
        have=sum(a for a,_ in n); out.append([f"{('General',ty,'Deviated')[i]} trait: "+' or '.join(F.text(k) for k in o),f'you have {have}, but none that can be used (locked, or too good to use up)' if have else '',', '.join(dict.fromkeys(src[w] for w,_ in o if w in src))])
    if out or not r or not r['steps'] or r['lines'][0]['full']: return out
    a=r['steps'][r['lines'][0]['n']-1]['aim']                     # there is some of everything, but not enough of it: say what the plan ends without
    for k in('skill','activity'):
        if F.num(a[k])<5: out.append([f'Another parent with {k} 5 and a fusion chance',f'this plan only reaches {k} {a[k]}',''])
    key=lambda t:(t.rsplit(' ',1)[0],t[-1]) if t[-1:].isdigit() else (t,'')
    for i,o in enumerate(F.top_for(sp,ty)):
        if o and not any(F.listed(sp,ty,i,key(t)) for t in a['traits']): out.append([f"More with a {('general',ty.lower(),'deviated')[i]} trait: "+' or '.join(F.text(k) for k in o),'what you have cannot be added to this line',', '.join(dict.fromkeys(src[w] for w,_ in o if w in src))])
    return out
SURE=.8                                                          # what counts as a high chance
def copy_goal(L,items,G,R,bad):
    """How many copying fusions to suggest: enough for a high chance at one perfect deviant that uses a copied trait. The kind whose
    missing trait is wanted most (rating, usage, how few there are) is chosen, a higher ranked deviant counting a little more. -> {n, species, get: [[trait, copies]], first}"""
    top=None; done={}; w={s['copy']['trait']:s['copy']['want'] for s in F.copies(L,bad,G,R,200)['steps']}; can=set(w)
    for sp in sorted({F.base(d['species']) for d in L if F.can_parent(d) and not d.get('keep')}):
        try: g=make(dict(species=sp,kind='best'),L,items,G)
        except ValueError: continue
        p,on,fo=recipe(g,items)
        if p<=0: continue
        n=1 if p>=SURE else math.ceil(math.log(1-SURE)/math.log(1-p)); N={}
        for k in fo:
            if k[0]=='fodder': N[k[1:]]=N.get(k[1:],0)+n
        for t in on: N[tuple(t)]=N.get(tuple(t),0)+math.ceil((n+1)/2)
        miss={F.text(k):c-h for k,c in N.items() if (h:=count(L,[],*k,G)[1])<c}
        if not miss or not set(miss)<=can: continue                 # nothing to copy for it, or copying alone cannot do it
        k=tuple(sorted(miss.items()))
        if k not in done:
            got={}; done[k]=0
            for i,s in enumerate(F.copies(L,bad,G,R,60,None,miss)['steps'],1):
                got[s['copy']['trait']]=got.get(s['copy']['trait'],0)+s['copy']['total']
                if all(got.get(t,0)>=c-.05 for t,c in miss.items()): done[k]=i; break
        r=(max(w[t] for t in miss)*(1+R.species(sp)/10),-done[k])
        if done[k] and (top is None or r>top[0]): top=(r,dict(n=done[k],species=sp,get=[[t,c] for t,c in k],first=miss))
    if top: return top[1]
    n=0
    for s in F.copies(L,bad,G,R,200)['steps']:                       # no such deviant: go on while a step is more likely than not to give a copy
        if s['copy']['total']<.5: break
        n+=1
    return dict(n=n,species='',get=[],first={})

def ideas(L,items,bad,G,R,most=3):
    """For the Simple side: good deviants that can be made now and beat the ones owned, the most worthwhile first."""
    import ranks
    n={}; out=[]
    for d in L:
        if F.can_parent(d) and not d.get('keep'): n[F.base(d['species'])]=n.get(F.base(d['species']),0)+1
    for sp in sorted((s for s in n if R.species(s)<ranks.X),key=lambda s:(-R.species(s),-n[s],s))[:10]:
        try: r=F.plan(L,items,bad,sp,grade=G)
        except ValueError: continue
        if not r['steps']: continue
        p=1; top=None
        for k,s in enumerate(r['steps'],1):                        # the point in the line that is worth the most and can really be reached
            p*=s['aim_chance']; gain=s['aim']['score']-r['have']
            if p>=.15 and gain>=10 and (top is None or p*gain>top[0]): top=(p*gain,k,p,s['aim'])
        if not top: continue
        _,k,p,a=top
        out.append((p**.5*a['score']*(1+R.species(sp)/6),dict(species=sp,rank=ranks.SCALE[R.species(sp)],steps=k,more=len(r['steps'])>k,chance=p,skill=a['skill'],activity=a['activity'],traits=a['traits'])))
    return [i for _,i in sorted(out,key=lambda z:-z[0])[:most]]

# ---------- tips above the list: good traits there are too few of ----------
FEW=2                                                            # a tip shows at this many or fewer
FOR={'Crack Shot':'weapon damage combat','Psychic Kid':'status damage combat','Power Rewind':'fast-recharging combat','Come As One':'strong crafting','Covert Energy':'high-power crafting',
     'Optimist':'high-mood','Cheer Up':'high-mood','A World of Charm':'mood-boosting dormant','Sweet Talk':'mood-boosting dormant','Dream Wild':'power-boosting dormant','Anti-Burnout':'power-boosting dormant',
     'Devoted Laborer':'long-working territory','Workaholic':'long-working territory','Voluntary Overtime':'mood-saving territory','Panovision':'fast-gathering territory'}
def hints(L,items,R,G):
    """Every trait of rank A and up that is best on some deviant, with FEW or fewer to use as fodder. Good deviants (rank S and up), locked ones and
    ones that cannot be fused do not count: they are used for what they are, or as parents. One that carries another top trait as well does not
    count either: it is saved for a fusion that needs both. -> [{trait, have, kind, like: [one or two species]}]"""
    use={}; out=[]; mine={F.base(d['species']) for d in L}; fod=[d for d in L if F.can_fodder(d) and not d.get('keep') and G.get(d['slot'],0)<F.GUARD]
    for sp,ty in F.SPECIES:
        for i,o in enumerate(F.best_for(sp,ty)):
            for k in o: use.setdefault(tuple(k),{})[sp]=('',ty.lower(),'')[i]
    tops=lambda t:R.points(t['name'],t['level'] or None)>=F.GOOD and any(fits(t,n,l) for n,l in use)
    for (n,l),S in use.items():
        p=R.points(n,l or None); have=count([d for d in fod if not any(tops(t) and not fits(t,n,l) for t in d['traits'])],items,n,l,G)[0]
        if R.trait(n,l or None)<3 or have>FEW: continue
        like=sorted(S,key=lambda s:(s not in mine,-R.species(s),s))[:2]
        out.append((p*p/100*(1+len(S)/len(F.SPECIES))/(1+have/5),dict(trait=F.text((n,l)),have=have,kind=FOR.get(n) or S[like[0]] or 'top',like=like)))
    return [h for _,h in sorted(out,key=lambda z:(-z[0],z[1]['trait']))]

# ---------- more of one deviant, without using any of them up ----------
def more(L,items,sp,bad,G,R,count=1,no=None,same=False):
    """A line of fusions that makes about `count` more of one species. One of them and a regular deviant of another species are the parents,
    so each fusion spends one chance of the species. It is never fodder, and neither is the other parent's species, which would lower the odds.
    Rare items (rank S and up, like the clock) are never spent here.
    The other parent and the fodder are picked for the best baby. A baby has a chance of its own, so it can go on in a later step.
    same: both parents are the wanted species, so every baby is one too. That spends two chances for each baby."""
    import itertools, ranks
    bad=set(bad); NO={str(k):{str(x) for x in v} for k,v in (no or {}).items()}; f_={d['slot']:F.fact(d) for d in L}; mine=[d for d in L if f_[d['slot']]['sp']==sp]; ty=type_of(sp,L)
    if not mine: raise ValueError(f'There is no {sp} in your list.' if sp else 'Choose a deviant first.')
    G,_=F.reserve(L,G,sp,ty); P=[d for d in L if F.can_parent(d) and not d.get('keep')]; A=[(d,1.0) for d in P if f_[d['slot']]['sp']==sp]
    if not A:
        if any(F.can_parent(d) for d in mine): raise ValueError(f'Every {sp} with a fusion chance is locked. Unlock one in your list first.')
        raise ValueError(f'Your list has {len(mine)} {sp}, but none that can be a parent: they have no fusion chance left or are linked. You need one with a chance to make more.')
    other=[d for d in P if f_[d['slot']]['sp']!=sp]
    if same and len(A)<2: raise ValueError(f'You need two unlocked {sp} with a fusion chance left to fuse them with each other, and you have one. Pair it with another species instead.')
    if not other and not same: raise ValueError(f'You need an unlocked deviant of another species with a fusion chance left, to go with your {sp}. If you left some out, allow one of them.')
    B=[d for d in other if G.get(d['slot'],0)<F.GUARD] or other; stock={i['id']:[i,F.item_fact(i),F.num(i['count'])] for i in items if F.num(i['count'])>0 and G.get(i['id'],0)<F.GUARD}
    pool=sorted((d for d in L if F.can_fodder(d) and not F.num(d['fusion']) and not d.get('keep') and f_[d['slot']]['sp']!=sp and G.get(d['slot'],0)<F.GUARD and not any(t['name'] in bad for t in d['traits'])),key=lambda d:(sum(R.points(t['name'],t['level'] or None)>=60 for t in d['traits']),G.get(d['slot'],0),R.score(d,bad)))
    typed=lambda f:tuple(k for k,t in f['typed'] if t==ty); part=F.lru_cache(None)(lambda i,k,sl:R.part(sp,ty,i,k,bad,sl)); dorm=F.lru_cache(None)(R.dormant)
    # what a fodder deviant has to add before it is used up; a clean one of a low rank costs next to nothing, so it fills an open slot
    dear=lambda d:2+sum(R.points(t['name'],t['level'] or None)>=60 for t in d['traits'])*4 if d['traits'] else .2+.2*G.get(d['slot'],0)
    def quality(a,b,fod):
        """Points of an average baby of the wanted species, on the 0 to 100 scale"""
        Z=F.slots(a,b,fod,ty,sp); sl=min(1,sum(p for z in Z for k,p in z.items() if k and dorm(k[0]))); return sum(p*((1-sl)*part(i,k,False)+sl*part(i,k,True)) for i,z in enumerate(Z) for k,p in z.items() if k)*100/ranks.FULL
    def rating(x,y): return sum(p*ranks.RATING[i] for r in(F.skill(F.num(x['skill']),F.num(y['skill']))[0],F.activity(F.num(x['activity']),F.num(y['activity']))) for i,p in enumerate(r))*100/ranks.FULL
    weak=F.extra(L,G,{sp}); W={d['slot'] for d in weak}
    def helpers(a,b,ban):
        g={}
        for d in pool:
            f=f_[d['slot']]; k=(f['general'],typed(f),f['deviated'],F.bare(f))
            if d['slot'] in busy or str(d['slot']) in ban or f['sp']==b['sp'] or F.unfit(f,sp,ty): continue
            if len(g.setdefault(k,[]))<3: g[k].append((d['slot'],f,dear(d)))
        for i,f,n in stock.values():
            if n>0 and str(i['id']) not in ban and not F.unfit(f,sp,ty): g['item',i['id']]=[(i['id'],f,2)]*min(3,n)
        q0=quality(a,b,()); Z=sorted(g.values(),key=lambda z:quality(a,b,(z[0][1],))-z[0][2]-q0,reverse=True); none=g.get(((),(),(),True))
        return Z[:9]+([none] if none and not any(z is none for z in Z[:9]) else [])+([w] if (w:=[(d['slot'],f_[d['slot']],.1+dear(d)) for d in weak if d['slot'] not in busy and str(d['slot']) not in ban and f_[d['slot']]['sp'] not in(a['sp'],b['sp'])][:3]) else [])      # clean ones always get a try
    busy=set(); steps=[]; total=0; count=max(1,min(50,count))
    while total<count-.05 and len(steps)<100:
        n=len(steps)+1; ban=NO.get(f'more{n}',set()); av=[(d,r) for d,r in A if d['slot'] not in busy and str(d['slot']) not in ban and r>=.2]
        if not av: break
        first=max(r for _,r in av); seen={}
        if same:                                                     # the ones already owned go first: what a baby gets is not certain yet
            own=[d for d,_ in av if not str(d['slot']).startswith('baby')]; new=[d for d,_ in av if str(d['slot']).startswith('baby')]
            pairs=[(x,1.0,y) for x,y in (itertools.combinations(own,2) if len(own)>1 else itertools.product(own,new) if own else itertools.combinations(new,2))]
        else: pairs=[(x,r,y) for (x,r),y in itertools.product([z for z in av if z[1]>=first-1e-9],[d for d in B if d['slot'] not in busy and str(d['slot']) not in ban])]
        cost=lambda y:0 if same else 1.5*G.get(y['slot'],0)
        for x,r,y in pairs:
            a,b=f_[x['slot']],f_[y['slot']]; v=quality(a,b,())+rating(x,y)-cost(y); k=(x['slot'],a['general'],b['general'],typed(b),b['deviated'],y['skill'],y['activity'])
            if k not in seen or v>seen[k][0]: seen[k]=(v,x,y,r)
        top=None
        for _,x,y,r in sorted(seen.values(),key=lambda z:-z[0])[:16]:
            a,b=f_[x['slot']],f_[y['slot']]; H=helpers(a,b,ban); base_=rating(x,y)-cost(y)
            for m in range(4):
                for ix in itertools.combinations_with_replacement(range(len(H)),m):
                    if any(ix.count(i)>len(H[i]) for i in set(ix)): continue
                    c=[H[i][ix[:j].count(i)] for j,i in enumerate(ix)]
                    if any(z[0] in W for z in c) and not F.boosts(a,b,tuple(f for _,f,_ in c),sp,ty): continue
                    v=quality(a,b,tuple(f for _,f,_ in c))+base_-sum(w for *_,w in c)
                    if top is None or v>top[0]+1e-9: top=(v,x,y,r,c)
        if not top: break
        _,x,y,r,c=top; fo=[f for _,f,_ in c]; det=F.detail(x,y,fo,bad); z=next(z for z in det['babies'] if z['species']==sp); best=lambda q:str(max(range(5),key=lambda j:q[j])+1)
        busy|={x['slot'],y['slot']}
        for i,_,_ in c:
            if i in stock: stock[i][2]-=1
            else: busy.add(i)
        mode=[max(o,key=lambda t:t['p']) for o in z['slots']]; tr=[t for t in mode if t['name']]
        baby=dict(slot=f'baby{n}',species=sp,type=ty,skill=best(det['skill']),activity=best(det['activity']),fusion='1',traits=[dict(name=t['name'],level=t['level']) for t in tr]); f_[baby['slot']]=F.fact(baby)
        A.append((baby,r*z['p'])); total+=r*z['p']; nice=sorted((t for o in z['slots'] for t in o if t['name'] and not t['bad'] and R.points(t['name'],t['level'] or None)>=F.GOOD),key=lambda t:-t['p'])
        steps.append(dict(a=x['slot'],b=y['slot'],fodder=[i for i,_,_ in c],no=sorted(ban),key=f'more{n}',aim=dict(species=sp,skill=baby['skill'],activity=baby['activity'],traits=[t['trait'] for t in tr],more=1),
            more=dict(p=z['p'],reach=r,after=str(x['slot'])[4:] if not same and str(x['slot']).startswith('baby') else '',good=[dict(trait=t['trait'],p=t['p']) for t in nice],dear=not same and G.get(y['slot'],0)>=F.GUARD),**det))
    return dict(steps=steps,more=True,same=bool(same),species=sp,asked=count,average=total,have=len(mine),chance=sum(1 for d in mine if F.can_parent(d) and not d.get('keep')),chain=False,shop=[],wanted=[],left=[])
