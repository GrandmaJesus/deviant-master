"""Projects for several deviants at once: how many of each, and whether quality or the amount comes first."""
import datetime, itertools, uuid
import fusion as F
import targets as T
MODES=('custom','best','many'); MOST=40                          # steps in one plan; it is planned again after every fusion anyway

def clean(b,L):
    """Checks a project from the page or the settings file. A member without traits of its own goes for the best there is."""
    M=[]; seen=set(); mode=b.get('mode') if b.get('mode') in MODES else 'best'
    for m in (b.get('members') or [])[:100]:
        sp=str(m.get('species') or '')[:80]; n=max(1,min(99,F.num(m.get('count') or 1)))
        if sp in seen: continue
        seen.add(sp); q=dict(species=sp,count=n,custom=bool(m.get('custom')),force=bool(m.get('force')))
        if q['custom']: g=T.make({**m,'kind':'custom'},L,[],{}); q.update(skill=g['skill'],activity=g['activity'],traits=[list(t) if t else None for t in g['traits']])
        elif not T.type_of(sp,L): raise ValueError(f'{sp or "That"} is not a deviant the program knows.')
        M.append(q)
    if not M: raise ValueError('Choose at least one deviant and how many you want.')
    return dict(id=str(b.get('id') or uuid.uuid4().hex[:8])[:12],kind='group',mode=mode,name=str(b.get('name') or '').strip()[:40] or 'My deviants',members=M)

def goal(g,m,L):
    """The exact wishes for a member, or None for the best there is."""
    return T.make({**m,'kind':'custom'},L,[],{}) if m['custom'] and g['mode']!='best' else None
def reached(d,w,bad):
    """Whether a deviant is all that was asked for: the player's own wishes, or 5/5 with a best trait in every slot."""
    if w: return F.aims(w)[3](d,bad)>=99
    f=F.fact(d); return F.num(d['skill'])==5 and F.num(d['activity'])==5 and not any(t['name'] in bad for t in d['traits']) and all(any(F.listed(f['sp'],f['type'],i,k) for k in z or (None,)) for i,z in enumerate((f['general'],tuple(k for k,_ in f['typed']),f['deviated'])))
def meets(d,w):
    """Force use: has every wanted trait and rating. Another trait, even a bad one, does not matter."""
    f=F.fact(d); Z=(f['general'],tuple(k for k,_ in f['typed']),f['deviated'])
    return F.num(d['skill'])>=w['skill'] and F.num(d['activity'])>=w['activity'] and all(not t or any(k[0]==t[0] and (not t[1] or k[1]==t[1]) for k in z) for t,z in zip(w['traits'],Z))
def stars(d): return F.num(d['skill'])+F.num(d['activity'])
def cheap(d,G):
    """What a deviant without traits costs as fodder: its rank, and within a rank a 3/3 goes before a 5/5"""
    return .2+.2*G.get(d['slot'],0)+.019*stars(d)
def state(g,L,bad):
    """What is owned of every member, best first. spare: what is left after the wanted number and one extra."""
    out=[]
    for m in g['members']:
        w=goal(g,m,L); b=frozenset(set(bad)-({t[0] for t in w['traits'] if t} if w else set())); s=F.aims(w)[3]; yes=(lambda d:meets(d,w)) if w and m['force'] else lambda d:reached(d,w,b)
        own=sorted((d for d in L if F.base(d['species'])==m['species']),key=lambda d:(-(bool(w) and m['force'] and yes(d)),-s(d,b),not d.get('keep'),d['slot'])); sc=[s(d,b) for d in own]
        out.append(dict(m=m,sp=m['species'],want=m['count'],goal=w,bad=b,own=own,score=sc,good=sum(yes(d) for d in own),spare=[d['slot'] for d in own[m['count']+1:] if not d.get('keep')],weakest=sc[m['count']-1] if len(sc)>=m['count'] else 0))
    return out
def view(b,L,bad):
    """A project the way the page shows it."""
    g=clean(b,L); S=state(g,L,bad)
    for m,s in zip(g['members'],S): m.update(type=T.type_of(m['species'],L),owned=len(s['own']),have=s['good'] if m['force'] and s['goal'] else len(s['own']),good=min(s['good'],m['count']),extra=len(s['spare']),near=s['own'][0]['slot'] if s['own'] else None,near_score=max(0,round(s['score'][0])) if s['own'] else 0)
    g['count']=sum(m['count'] for m in g['members']); g['made']=sum(min(m['have'],m['count']) for m in g['members']); g['good']=sum(m['good'] for m in g['members']); g['left']=g['count']-g['good']; return g
def parts(g,L,items,G):
    """The members as single targets, for the list of what is needed. With the amount first there is no exact list."""
    if g['mode']=='many': return []
    return [{**T.make({**m,'kind':'custom'} if m['custom'] and g['mode']!='best' else dict(species=m['species'],kind='best'),L,items,G),'id':g['id'],'count':m['count'],'left':m['count']-m['good']} for m in g['members']]

def lost(H,s,now=None):
    """Whether to stop using up finished ones of this member: the last try used one as fodder and failed, right after another fusion that failed.
    So a line that breaks gets one new start, and when that fails too it is over (the player, 2027-01-01). Forgotten after a day. H: newest first"""
    w,sp=s['goal'],s['sp']; now=now or datetime.datetime.now(); has=lambda e:meets({'type':w['type'],**e,'slot':0},w); R=[]
    for e in H:
        try: age=(now-datetime.datetime.strptime(e['when'],'%Y-%m-%d %H:%M')).total_seconds()
        except ValueError: continue
        fod=[f for f in e['fodder'] if f.get('species')]; par=[e['a'],e['b']]; mine=any(F.base(x['species'])==sp for x in par)
        if age>86400: break
        if mine and any(has(x) for x in par+fod): R.append((F.base(e['baby']['species'])==sp and has(e['baby']),not any(has(x) for x in par)))
        if len(R)==2: break
    return len(R)==2 and not R[0][0] and R[0][1] and not R[1][0]
def plan(b,L,items,bad,G,tell=lambda p:None,no=None,hist=()):
    """Quality first: one line of fusions for each member towards its best, then fusions for the numbers that are short.
    Amount first: the numbers, then better ones of whatever there is enough of.
    With the amount first, members are never fodder or the second parent, apart from what is spare. A first parent stays in the list, so that is always fine.
    Members with force use go first of all, and may use their own species. With goals of their own, only the ones that meet them count."""
    g=clean(b,L); S=state(g,L,bad); NO={str(k):[str(x) for x in v] for k,v in (no or {}).items()}; names={s['sp'] for s in S}
    spare={i for s in S for i in s['spare']}; held={d['slot'] for s in S for d in s['own']}-spare; best={d['slot'] for s in S for d,x in zip(s['own'],s['score']) if d is s['own'][0] or reached(d,s['goal'],s['bad'])}
    live=[dict(d) for d in L]; stock=[dict(i) for i in items]; steps=[]; shop={}; wanted={}; stuck={}; made={s['sp']:0 for s in S}; sect=[]
    def spend(s):
        """What a planned step uses cannot be used by another one."""
        pa={s['a'],s['b']}; fo=set(s['fodder']); live[:]=[d for d in live if d['slot'] not in fo]
        for d in live:
            if d['slot'] in pa: d['keep']=True
        for i in stock: i['count']=max(0,F.num(i['count'])-sum(f==i['id'] for f in s['fodder']))
    def better(s,strict):
        """One line of fusions towards a better one of this member than the weakest of those that count."""
        sp=s['sp']; ban={k[len(sp)+1:]:v for k,v in NO.items() if k.startswith(sp+'!')}; order=sorted(live,key=lambda d:F.base(d['species']) in names and d['slot'] not in spare)
        if s['good']>=s['want']: return
        try: r=F.plan(order,stock,s['bad'],sp,grade=G,goal=s['goal'],no=ban,hold=held if strict else frozenset(),nofod=held if strict else best,floor=s['weakest'],names=names)
        except ValueError as e: stuck.setdefault(sp,str(e)); return
        Z=r['steps']
        if not Z or Z[-1]['aim']['score']<=s['weakest']+1 or len(steps)+len(Z)>MOST: return
        at=len(steps); new=lambda x:f'baby{int(x[4:])+at}' if str(x).startswith('baby') else x
        for k,z in enumerate(Z):
            z.update(a=new(z['a']),b=new(z['b']),fodder=[new(f) for f in z['fodder']],key=f'{sp}!{k}',last=k==len(Z)-1); steps.append(z); spend(z)
            made[sp]+=next((y['p'] for y in z['babies'] if y['species']==sp),0)
        for h in r['shop']:
            if h['id'] not in shop or h['gain']>shop[h['id']]['gain']: shop[h['id']]={**h,'step':h['step']+at}
        for w in r['wanted']: wanted.setdefault(w['trait'],w)
        sect.append(dict(kind='better',species=sp,first=at,n=len(Z),total=r['total'],score=Z[-1]['aim']['score'],now=s['weakest']))
    exact=lambda s:s['m']['force'] and s['goal']                 # only what meets the goals counts
    def forced():
        for s in S:
            if not s['m']['force']: continue
            sp=s['sp']; at=len(steps); n=0; A=[(d,1.0) for d in live if F.can_parent(d) and not d.get('keep') and F.base(d['species'])==sp]; short=lambda:s['want']-(s['good'] if exact(s) else len(s['own']))-made[sp]
            # using up a finished one starts a line that has to make more than it costs, or it is taken out again and nothing more is tried
            line=None; over=bool(exact(s)) and lost(hist,s)
            def pays(): return line is None or made[sp]-line['made']>.05
            while len(steps)<MOST and short()>.05:
                n+=1; key=f'{sp}*{n}'; ban=set(NO.get(key,())); A=[z for z in A if not z[0].get('keep')]; used=0
                if exact(s): z=push(s,A,live,stock,names,spare,G,ban,len(steps)+1)
                else: z=grow(s,A,[d for d in live if F.base(d['species'])!=sp or F.can_parent(d) or d['slot'] in spare],stock,names-{sp},spare,G,ban,len(steps)+1)
                if not z: break
                if exact(s): step,baby,reach,used=z
                if used:
                    if over:
                        if short()>.05: stuck[sp]=f"The new start with a finished {sp} failed too, so the plan stops using them up. It may try again a day after that fusion."
                        break
                    if not pays(): break
                    line=dict(made=made[sp],at=len(steps),live=list(live),keep={d['slot']:d.get('keep') for d in live},count=[i['count'] for i in stock])
                if exact(s): pass
                else: step,baby,reach=z; step['more']['force']=True
                step['key']=key; steps.append(step); spend(step); made[sp]+=reach-used
                for d,_ in A:
                    if d['slot'] in(step['a'],step['b']): d['keep']=True
                A.append((baby,reach)); tell(min(.9,len(steps)/MOST))
            if not pays():
                made[sp]=line['made']; live[:]=line['live']; del steps[line['at']:]
                for d in live: d['keep']=line['keep'][d['slot']]
                for i,c in zip(stock,line['count']): i['count']=c
                if short()>.05: stuck[sp]=f"More fusions for {sp} would use up a finished one and make less than one back on average, so the plan stops here."
            if exact(s) and not n: continue
            if exact(s) and short()>.05 and len(steps)==at and sp not in stuck: stuck[sp]=f"No fusion with what you have can give a {sp} that meets your goals. You need one with a fusion chance, and something that brings the traits you want."
            if len(steps)>at: sect.append(dict(kind='force',species=sp,first=at,n=len(steps)-at))
    def numbers():
        """Fusions for the members that are short, the one furthest behind first."""
        at=len(steps); A={}; gone=set(); nth={}; short=lambda s:s['want']-len(s['own'])-made[s['sp']]
        for s in S: A[s['sp']]=[(d,1.0) for d in live if F.can_parent(d) and not d.get('keep') and F.base(d['species'])==s['sp']]
        while len(steps)<MOST:
            todo=[s for s in S if s['sp'] not in gone and not exact(s) and short(s)>.05]
            if not todo: break
            s=max(todo,key=lambda s:short(s)/s['want']); sp=s['sp']; nth[sp]=nth.get(sp,0)+1; key=f'{sp}#{nth[sp]}'; z=grow(s,[x for x in A[sp] if not x[0].get('keep')],live,stock,names,spare,G,set(NO.get(key,())),len(steps)+1)
            if not z: gone.add(sp); continue
            step,baby,reach=z; step['key']=key; steps.append(step); spend(step); made[sp]+=reach
            for d,_ in A[sp]:
                if d['slot'] in(step['a'],step['b']): d['keep']=True
            A[sp].append((baby,reach)); tell(min(.9,len(steps)/MOST))
        for s in S:
            if s['sp'] in gone and short(s)>.05:
                n=sum(bool(F.can_parent(d)) for d in s['own']); stuck[s['sp']]=f"You have no {s['sp']} yet. Get one with a fusion chance first." if not s['own'] else f"None of your {len(s['own'])} {s['sp']} has a fusion chance left, so you need one that does." if not n else f"Every {s['sp']} with a fusion chance is locked or already used in this plan, or no second parent is left that is not in this project."
        if len(steps)>at: sect.append(dict(kind='number',species='',first=at,n=len(steps)-at))
    forced()
    if g['mode']=='many':
        numbers()
        for k,s in enumerate(S):
            if len(s['own'])>=s['want'] and not exact(s): better(s,True)
            tell(.9+.09*k/len(S))
    else:
        for k,s in enumerate(S):
            if not exact(s): better(s,False)
            tell(.9*k/len(S))
        numbers()
    for s in steps: s.pop('_',None)
    return dict(group=True,chain=True,mode=g['mode'],project=g['id'],steps=steps,sections=sect,shop=sorted(shop.values(),key=lambda h:-h['gain']),wanted=list(wanted.values())[:8],left=[],species='',stuck=[[k,v] for k,v in stuck.items()],
        short=[[s['sp'],s['want']-h,round(min(made[s['sp']],s['want']-h),2)] for s in S for h in [s['good'] if exact(s) else len(s['own'])] if h<s['want']],spare=[[s['sp'],len(s['spare'])] for s in S if s['spare']])

def push(s,A,live,stock,names,spare,G,ban,n):
    """Force use, for a member with goals of its own: the fusion most likely to give one that meets them. Its own species may be both parents and
    fodder. One that already meets the goals is only used up when none that can be a parent has the traits. -> step, baby, chance, how many of those are used up"""
    sp,w,bad=s['sp'],s['goal'],s['bad']; T,ty,ms,ma=w['traits'],w['type'],w['skill'],w['activity']; wo=F.aims(w)[1]; by={d['slot']:d for d in live}; by.update({d['slot']:d for d,_ in A}); fact=F.lru_cache(None)(lambda i:F.fact(by[i]))
    hit=lambda k,t:k and k[0]==t[0] and (not t[1] or k[1]==t[1]); inslot=lambda f:tuple(F.gives(f,i,ty,sp) for i in range(3))
    brings=lambda f:sum(any(hit(k,t) for k in z) for t,z in zip(T,inslot(f)) if t); all_=sum(map(bool,T)); free=lambda d:F.base(d['species']) not in names or d['slot'] in spare or F.base(d['species'])==sp
    A=[(d,r) for d,r in A if r>=.2 and not d.get('keep') and str(d['slot']) not in ban]
    if not A: return
    G,_=F.reserve(live,G,sp,ty,{t[0] for t in T if t})
    B=[d for d,r in A if r==1]+[d for d in live if F.can_parent(d) and not d.get('keep') and F.base(d['species'])!=sp and free(d) and str(d['slot']) not in ban and G.get(d['slot'],0)<F.GUARD]
    ready=any(all_ and brings(fact(d['slot']))==all_ for d,_ in A); done=lambda d:meets(d,w); bare=dict(sp='-',type=ty,general=(),typed=(),deviated=(),item=False)
    def value(x,y,r,fo):
        """-> worth, chance that the goals are met"""
        a,b=fact(x['slot']),fact(y['slot']); q=F.species_odds(a,b,fo).get(sp,0); e=0; sk,ac=F.skill(F.num(x['skill']),F.num(y['skill']))[0],F.activity(F.num(x['activity']),F.num(y['activity']))
        for t,(i,z) in zip(T,enumerate(F.slots(a,b,fo,ty,sp))):
            if t: q*=sum(p for k,p in z.items() if hit(k,t))
            else: e+=sum(p*wo(sp,ty,i,k,bad) for k,p in z.items())
        g=q*sum(sk[ms:])*sum(ac[ma:]); return r*(100*g+25*q+6*q*e+q*sum(i*(u+v) for i,(u,v) in enumerate(zip(sk,ac))))-1.5*G.get(y['slot'],0)*(b['sp']!=sp),g
    pool=[]
    for d in sorted(live,key=lambda d:(G.get(d['slot'],0),stars(d))):
        if not F.can_fodder(d) or F.num(d['fusion']) or d.get('keep') or not free(d) or str(d['slot']) in ban: continue
        f=fact(d['slot']); good=done(d); own=f['sp']==sp
        if good and own and ready or not brings(f) and (F.unfit(f,sp,ty) or any(t['name'] in bad for t in d['traits']) or G.get(d['slot'],0)>=F.GUARD): continue
        pool.append((d['slot'],f,(60 if good and own else 2+G.get(d['slot'],0) if d['traits'] else cheap(d,G)),good and own))
    weak={d['slot'] for d in F.extra(live,G,{*names,sp}) if str(d['slot']) not in ban}; pool+=[(d['slot'],fact(d['slot']),.5+cheap(d,G),False) for d in live if d['slot'] in weak]; wish={t[0] for t in T if t}
    for i in stock:
        if F.num(i['count'])>0 and str(i['id']) not in ban and not F.unfit(F.item_fact(i),sp,ty,{t[0] for t in T if t}): pool+=[(i['id'],F.item_fact(i),2,False)]*min(3,F.num(i['count']))
    pool.sort(key=lambda z:(z[2],-sum(F.num(by[z[0]][k]) for k in('skill','activity')) if z[3] else 0)); src=next((z[1] for z in pool if brings(z[1])),None); ideal=(src,bare,bare) if src and not ready else (bare,)*3
    if any(z[3] for z in pool): pool=[z for z in pool if not z[3]]+[min((z for z in pool if z[3]),key=lambda z:sum(F.num(by[z[0]][k]) for k in('skill','activity')))]     # the weakest of those goes first
    mine=min(3,sum(z[1]['sp']==sp and F.bare(z[1]) for z in pool)); ideals=[ideal]+([({**bare,'sp':sp},)*mine+(bare,)*(3-mine)] if ready and mine else [])      # clean ones of its own species help twice
    pairs=sorted(((max(value(x,y,r,o)[0] for o in ideals),i,x,y,r) for i,((x,r),y) in enumerate(itertools.product(A,B)) if x['slot']!=y['slot']),key=lambda z:(-z[0],z[1]))[:12]; win=None
    for _,_,x,y,r in pairs:
        H={}
        for z in pool:
            f=z[1]; k=(f['sp'] in(sp,F.base(y['species'])) and f['sp'],*inslot(f),F.bare(f),z[3],f['item'],z[0] in weak)
            if z[0] in weak and f['sp']==F.base(y['species']): continue
            if len(H.setdefault(k,[]))<3: H[k].append(z)
        H=sorted(H.values(),key=lambda z:(-brings(z[0][1]),not F.bare(z[0][1]),z[0][2]-value(x,y,r,(z[0][1],))[0]))[:9]
        for m in range(4):
            for ix in itertools.combinations_with_replacement(range(len(H)),m):
                if any(ix.count(i)>len(H[i]) for i in set(ix)): continue
                c=[H[i][ix[:j].count(i)] for j,i in enumerate(ix)]; fo=tuple(z[1] for z in c)
                if sum(z[3] for z in c)>1 or not F.careful(fact(x['slot']),fact(y['slot']),fo,G,{t[0] for t in T if t}): continue
                if any(z[0] in weak for z in c) and not F.boosts(fact(x['slot']),fact(y['slot']),fo,sp,ty,wish): continue
                v,g=value(x,y,r,fo); v-=sum(0 if z[3] else z[2] for z in c)
                if g<.6 and any(z[3] for z in c): continue           # never on a coin flip: when a better try failed, it stops instead of going on at a lower chance (the player, 2027-01-01)
                if g>1e-6 and (win is None or v>win[0]+1e-9): win=(v,x,y,r,c,g)
    if not win: return
    _,x,y,r,c,g=win; det=F.detail(x,y,[z[1] for z in c],bad); z=next(z for z in det['babies'] if z['species']==sp); most=lambda q,m:str(max(range(5),key=lambda j:(q[j]>0 and j+1>=m,q[j]))+1); used=sum(q[3] for q in c)
    tr=[dict(name=t[0],level=next((k['level'] for k in o if hit((k['name'],k['level']),t)),t[1])) if t else max(o,key=lambda k:k['p']) for t,o in zip(T,z['slots'])]
    baby=dict(slot=f'baby{n}',species=sp,type=ty,skill=most(det['skill'],ms),activity=most(det['activity'],ma),fusion='1',traits=[dict(name=t['name'],level=t['level']) for t in tr if t['name']])
    return dict(a=x['slot'],b=y['slot'],fodder=[q[0] for q in c],no=sorted(ban),aim=dict(species=sp,skill=baby['skill'],activity=baby['activity'],traits=[F.text((t['name'],t['level'])) for t in baby['traits']],more=1),
        more=dict(p=g,reach=r,after=str(x['slot'])[4:] if str(x['slot']).startswith('baby') else '',good=[],dear=False,extras=0,force=True,used=used,skill=ms,activity=ma,want=[list(t) for t in T if t]),**det),baby,r*g,used

def grow(s,A,live,stock,names,spare,G,ban,n):
    """One more of a member: the fusion most likely to give one, and as good as possible. -> step, baby, chance that it is there"""
    sp,w,bad=s['sp'],s['goal'],s['bad']; bf,wo,li,score,rs,ra,ms,ma=F.aims(w); asked={t[0] for t in w['traits'] if t} if w else set(); fact=F.lru_cache(None)(lambda i:F.fact(by[i])); by={d['slot']:d for d in live}; by.update({d['slot']:d for d,_ in A})
    A=[(d,r) for d,r in A if r>=.2 and str(d['slot']) not in ban]
    if not A: return
    top=max(r for _,r in A); A=[z for z in A if z[1]>=top-1e-9]; G,_=F.reserve(live,G,sp,A[0][0]['type'],asked); free=lambda d:F.base(d['species']) not in names or d['slot'] in spare
    B=[d for d in live if F.can_parent(d) and not d.get('keep') and free(d) and str(d['slot']) not in ban]; B=[d for d in B if G.get(d['slot'],0)<F.GUARD] or B
    if not B: return
    ty=next(d['type'] for d,_ in A); good=lambda d:sum(any(F.listed(x,t,i,k) for i in range(3) for k in[(z['name'],z['level'])]) for z in d['traits'] for x,t in[(sp,ty)])
    def rating(x,y): return 15*sum(p*v for p,v in zip(F.skill(F.num(x['skill']),F.num(y['skill']))[0],rs))+15*sum(p*v for p,v in zip(F.activity(F.num(x['activity']),F.num(y['activity'])),ra))
    def value(a,b,fod,rt):                                       # a likely fusion counts most, then how good the baby is on average
        return F.species_odds(a,b,fod).get(sp,0)*(100+rt+sum(p*F.PART[i]*wo(sp,ty,i,k,bad) for i,z in enumerate(F.slots(a,b,fod,ty,sp)) for k,p in z.items()))
    pairs={}
    for (x,r),y in itertools.product(A,B):
        if x['slot']==y['slot']: continue
        a,b=fact(x['slot']),fact(y['slot']); v=value(a,b,(),rating(x,y))-1.5*G.get(y['slot'],0); k=(a['general'],a['typed'],a['deviated'],x['skill'],x['activity'],b['sp']==sp,b['general'],b['typed'],b['deviated'],y['skill'],y['activity'])
        if k not in pairs or v>pairs[k][0]: pairs[k]=(v,x,y,r)
    if not pairs: return
    pool=sorted((d for d in live if F.can_fodder(d) and not F.num(d['fusion']) and not d.get('keep') and free(d) and G.get(d['slot'],0)<F.GUARD and str(d['slot']) not in ban and not any(t['name'] in bad for t in d['traits'])),key=lambda d:(G.get(d['slot'],0),len(d['traits']),stars(d)))
    weak=F.extra(live,G,{*names,sp}); weak=[d for d in weak if str(d['slot']) not in ban]; W={d['slot'] for d in weak}
    def helpers(a,b,rt,v0):
        q={}
        for d in pool:
            f=fact(d['slot'])
            if f['sp']==b['sp']!=sp: continue                    # it would make the other baby more likely
            k=(f['sp']==sp,f['general'],tuple(x for x,t in f['typed'] if t==ty),f['deviated'],F.bare(f))
            if len(q.setdefault(k,[]))<3: q[k].append((d['slot'],f,1+3*good(d) if d['traits'] else cheap(d,G)))
        for i in stock:
            if F.num(i['count'])>0 and str(i['id']) not in ban: q['item',i['id']]=[(i['id'],F.item_fact(i),2)]*min(3,F.num(i['count']))
        Z=sorted(q.values(),key=lambda z:-value(a,b,(z[0][1],),rt)+z[0][2]); none=next((z for z in Z if not z[0][1]['item'] and not(z[0][1]['general'] or z[0][1]['typed'] or z[0][1]['deviated'])),None); return Z[:7]+([none] if none and not any(z is none for z in Z[:7]) else [])+([w] if (w:=[(d['slot'],fact(d['slot']),.1+cheap(d,G)) for d in weak if F.base(d['species']) not in(a['sp'],b['sp'])][:3]) else [])
    win=None
    for v0,x,y,r in sorted(pairs.values(),key=lambda z:-z[0])[:10]:
        a,b,rt=fact(x['slot']),fact(y['slot']),rating(x,y); H=helpers(a,b,rt,v0); pay=1.5*G.get(y['slot'],0)
        for m in range(4):
            for ix in itertools.combinations_with_replacement(range(len(H)),m):
                if any(ix.count(i)>len(H[i]) for i in set(ix)): continue
                c=[H[i][ix[:j].count(i)] for j,i in enumerate(ix)]; fo=tuple(f for _,f,_ in c)
                if not F.careful(a,b,fo,G,asked) or any(z[0] in W for z in c) and not F.boosts(a,b,fo,sp,ty,asked): continue
                v=value(a,b,fo,rt)-pay-sum(q for *_,q in c)
                if win is None or v>win[0]+1e-9: win=(v,x,y,r,c)
    _,x,y,r,c=win; det=F.detail(x,y,[f for _,f,_ in c],bad); z=next(z for z in det['babies'] if z['species']==sp); most=lambda q:str(max(range(5),key=lambda j:q[j])+1)
    tr=[t for t in (max(o,key=lambda t:t['p']) for o in z['slots']) if t['name']]; baby=dict(slot=f'baby{n}',species=sp,type=ty,skill=most(det['skill']),activity=most(det['activity']),fusion='1',traits=[dict(name=t['name'],level=t['level']) for t in tr])
    nice=sorted((t for i,o in enumerate(z['slots']) for t in o if t['name'] and not t['bad'] and F.num(t['p']*100//1) and (li(sp,ty,i,(t['name'],t['level'])) and bool(bf(sp,ty)[i]) or wo(sp,ty,i,(t['name'],t['level']),bad)>=.5 and bool(bf(sp,ty)[i]))),key=lambda t:-t['p'])
    return dict(a=x['slot'],b=y['slot'],fodder=[i for i,_,_ in c],no=sorted(ban),aim=dict(species=sp,skill=baby['skill'],activity=baby['activity'],traits=[t['trait'] for t in tr],more=1),
        more=dict(p=z['p'],reach=r,after=str(x['slot'])[4:] if str(x['slot']).startswith('baby') else '',good=[dict(trait=t['trait'],p=t['p']) for t in nice],dear=G.get(y['slot'],0)>=F.GUARD,extras=sum(i in spare for i,_,_ in c)),**det),baby,r*z['p']
