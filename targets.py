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
        for o in F.best_for(sp,ty):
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
                for i,z in enumerate(F.slots(par(pa[0]),par(pa[1]),tuple(f for _,f in fo),ty)):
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

# ---------- tips above the list: good traits there are too few of ----------
FEW=2                                                            # a tip shows at this many or fewer
FOR={'Crack Shot':'weapon damage combat','Psychic Kid':'status damage combat','Power Rewind':'fast-recharging combat','Come As One':'strong crafting','Covert Energy':'high-power crafting',
     'Optimist':'high-mood','Cheer Up':'high-mood','A World of Charm':'mood-boosting dormant','Sweet Talk':'mood-boosting dormant','Dream Wild':'power-boosting dormant','Anti-Burnout':'power-boosting dormant',
     'Devoted Laborer':'long-working territory','Workaholic':'long-working territory','Voluntary Overtime':'mood-saving territory','Panovision':'fast-gathering territory'}
def hints(L,items,R,G,top=3):
    """The most useful good traits with FEW or fewer to use as fodder. Good deviants (rank S and up), locked ones and
    ones that cannot be fused do not count: they are used for what they are, or as parents. -> [{trait, have, kind, like: [one or two species]}]"""
    use={}; out=[]; mine={F.base(d['species']) for d in L}; fod=[d for d in L if F.can_fodder(d) and not d.get('keep') and G.get(d['slot'],0)<F.GUARD]
    for sp,ty in F.SPECIES:
        for i,o in enumerate(F.best_for(sp,ty)):
            for k in o: use.setdefault(tuple(k),{})[sp]=('',ty.lower(),'')[i]
    for (n,l),S in use.items():
        p=R.points(n,l or None); have=count(fod,items,n,l,G)[0]
        if p<F.GOOD or have>FEW: continue
        like=sorted(S,key=lambda s:(s not in mine,-R.species(s),s))[:2]
        out.append((p*p/100*(1+len(S)/len(F.SPECIES))/(1+have/5),dict(trait=F.text((n,l)),have=have,kind=FOR.get(n) or S[like[0]] or 'top',like=like)))
    return [h for _,h in sorted(out,key=lambda z:(-z[0],z[1]['trait']))[:top]]
