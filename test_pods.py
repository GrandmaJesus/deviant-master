"""Checks of the pods planner. Run: python test_pods.py"""
import copy, itertools, random
import fusion as F, pods, ranks
BAD=F.BAD; R=ranks.Ranks(); TY=dict(F.SPECIES); N=itertools.count(1)
def dev(sp,sk,ac,*tr,fu=1,**k):
    return dict(slot=next(N),species=sp,type=pods.T.type_of(F.base(sp),[]),skill=str(sk),activity=str(ac),fusion=str(fu),linked=False,traits=[dict(name=n,level=l) for n,l in(t if isinstance(t,tuple) else (t,'') for t in tr)],**k)
def run(P,L,goal=None,items=(),no=None):
    G={d['slot']:R.deviant(d,BAD) for d in L}; G.update({i['id']:R.item(i) for i in items}); return pods.plan([{**p,'id':f'p{n}'} for n,p in enumerate(P)],goal,L,list(items),BAD,G,R,no=no)
OPT=('Optimist','5'); CHARM='A World of Charm'
def brute(a,b,fod,sp,g):
    """The chance of a good enough baby, straight from the program's own odds, without the shortcut that counts traits"""
    fa,fb=F.fact(a),F.fact(b); fo=[F.item_fact(f) if 'kind' in f else F.fact(f) for f in fod]; ty=a['type'] if fa['sp']==sp else b['type']; t=0
    for ks in itertools.product(*[z.items() for z in F.slots(fa,fb,fo,ty,sp)]):
        p=1; good=0; spoiled=False
        for i,(k,q) in enumerate(ks):
            p*=q
            if k: c=pods.kind(sp,ty,i,k,frozenset(BAD),g['nobad']); good+=c=='g'; spoiled|=c=='b'
        if good>=g['good'] and not spoiled: t+=p
    return t*F.species_odds(fa,fb,fo).get(sp,0)*sum(F.skill(int(a['skill']),int(b['skill']))[0][g['skill']:])*sum(F.activity(int(a['activity']),int(b['activity']))[g['activity']:])

def test_two_of_a_kind_before_a_coin_flip():
    L=[dev('Nutcracker',5,5,OPT),dev('Nutcracker',5,5,CHARM),dev('Extradimensional Cat',5,5,CHARM)]+[dev('Dr. Teddy',1,1,fu=0) for _ in range(3)]
    r=run([dev('Nutcracker',2,2)],L); s=r['steps'][0]; assert abs(s['goal_p']-.64*.99)<1e-9      # two lone traits at 80%, always a Nutcracker, skill 4 or 5 in 99%
    assert r['pods'][0]['status']=='fuse' and {s['a'],s['b']}=={L[0]['slot'],L[1]['slot']},r['pods']
    assert r['pods'][0]['same']>r['pods'][0]['mixed']
def test_mixed_only_when_nothing_else():
    L=[dev('Nutcracker',5,5,OPT),dev('Extradimensional Cat',5,5,CHARM)]+[dev('Nutcracker',2,2,fu=0) for _ in range(3)]
    r=run([dev('Nutcracker',2,2)],L); assert r['pods'][0]['status']=='gamble' and r['steps'][0]['cross']=='Extradimensional Cat'
def test_owned_one_needs_no_fusion():
    L=[dev('Nutcracker',4,4,OPT,CHARM,fu=0),dev('Nutcracker',5,5,OPT,CHARM),dev('Nutcracker',5,5,CHARM)]
    r=run([dev('Nutcracker',2,2),dev('Nutcracker',1,1),dev('Nutcracker',4,5,OPT,CHARM)],L)
    assert [p['status'] for p in r['pods']]==['swap','swap','ok'] and len({p['slot'] for p in r['pods'][:2]})==2 and not r['steps']
def test_stuck_says_what_to_get():
    r=run([dev('Nutcracker',2,2),dev('H37',1,1)],[dev('Nutcracker',2,2),dev('Nutcracker',2,1),dev('H37',5,5,OPT,'Panovision',fu=0)])
    a,b=r['pods']; assert a['status']=='stuck' and any(z['kind']=='parent' for z in a['need']),a
    assert b['status']=='swap'                                   # it went on down the list
    r=run([dev('H37',1,1)],[dev('Nutcracker',5,5)]); assert 'H37 with a fusion chance' in r['pods'][0]['need'][0]['what']
def test_always_a_tip():
    r=run([dev('Nutcracker',4,4,OPT,CHARM)],[dev('Nutcracker',4,4,OPT),dev('Nutcracker',4,4)]); assert r['tips'] and r['tips'][0]['better']
def test_rare_item_is_not_gambled():
    clock=dict(id='i1',kind='item',name='Desktop Electronic Clock',trait='Precision Moment',count=1); L=[dev('Nutcracker',5,5,OPT),dev('Nutcracker',5,5,'Moonlight Assault')]
    for s in run([dev('Nutcracker',1,1)],L,items=[clock])['steps']: assert 'i1' not in s['fodder']
def test_filling_in():
    d,m=pods.check(dict(species='Nutcracker',skill='4',traits=[dict(name='Optimist',level='')]),[]); assert [x for x,_ in m]==['activity','traits']
    ok=dict(species='Nutcracker',skill='4',activity='4',notraits=True); assert pods.check(ok,[])[1]==[] and [x for x,_ in pods.check(ok,[],True)[1]]==['fusion']
    assert [x for x,_ in pods.check({**ok,'fusion':'1'},[],True)[1]]==['linked'] and not pods.check({**ok,'fusion':'1','linked':False},[],True)[1]
def crowd(seed,n=70):
    r=random.Random(seed); sp=['Nutcracker','H37','Paper Doll','Extradimensional Cat','Rebecca',"Lonewolf's Whisper",'Atomic Snail','Tar Pudding']; T_=[OPT,('Cheer Up','3'),('Cheer Up','1'),('Feeling Blue','1'),CHARM,'Sweet Talk','Panovision','Voluntary Overtime','Come As One','Crack Shot','Psychic Kid',('Power Rewind','2'),'Moonlight Assault','Brute Force Rules','Lazy Bones']
    L=[]
    for _ in range(n):
        seen=set(); tr=[]
        for t in r.sample(T_,r.choice((0,0,1,2,3))):
            s=F.slot_of(t[0] if isinstance(t,tuple) else t)
            if s not in seen and not(s in F.TYPES and seen&set(F.TYPES)): seen.add(s); tr.append(t)
        L.append(dev(r.choice(sp),r.randint(1,5),r.randint(1,5),*tr,fu=r.choice((0,1)),**({'keep':True} if r.random()<.06 else {}))); L[-1]['linked']=r.random()<.06
    P=[dev(s,r.randint(1,4),r.randint(1,4)) for s in r.sample(sp,5)]
    return P,L,[dict(id='w',kind='animal',name='Wolf',trait='Moonlight Assault',count=2)]
def test_chances_and_materials():
    """On made-up lists: every chance is the program's own, nothing is used twice, locked and linked ones stay out, pods are never used."""
    n=0
    for seed in range(12):
        P,L,items=crowd(seed); before=copy.deepcopy((P,L,items)); g=pods.clean_goal(None); r=run(P,L,items=items); assert before==(P,L,items)
        by={d['slot']:d for d in L}; its={i['id']:i for i in items}; used=[]; pa=[]; pod={p['slot'] for p in P}; kept={p['slot'] for p in r['pods'] if p['status']=='swap'}|{p['fornow'] for p in r['pods'] if 'fornow' in p}
        for p in r['pods']:
            for s in r['steps'][p.get('first',0):p.get('first',0)+p.get('n',0)]:
                x=[s['a'],s['b']]; assert not (set(x)|set(s['fodder']))&(pod|kept)
                for i in x:
                    if not str(i).startswith('baby'): assert F.can_parent(by[i]) and not by[i].get('keep'); pa.append(i)
                for f in s['fodder']:
                    used.append(f)
                    if f in by: assert not by[f].get('keep')
                if all(i in by for i in x): n+=1; assert abs(brute(by[x[0]],by[x[1]],[by.get(f) or its[f] for f in s['fodder']],p['species'],g)-s['goal_p'])<1e-9,(seed,s['goal_p'])
        assert len(pa)==len(set(pa)) and not set(pa)&set(used) and len([f for f in used if f in by])==len({f for f in used if f in by}) and used.count('w')<=2
    assert n>5,n
def test_first_step_is_the_best_there_is():
    """With one fusion to go, no pair with any fodder does better than the plan's own by more than what the fodder is worth."""
    n=0
    for seed in range(20,32):
        P,L,_=crowd(seed,30); g=pods.clean_goal(dict(good=1))
        for p in P[:2]:
            G={d['slot']:R.deviant(d,BAD) for d in L}; m=pods.Maker(p['species'],p['type'],g,L,[],BAD,G); Q=m.pairs()
            if not Q: continue
            par=[d for d in L if F.can_parent(d) and not d.get('keep')]; fod=[z[0] for z in m.pool if not z[4]]; by={d['slot']:d for d in L}; A={d['slot'] for x in m.A for d in x[2]}; B=A|{d['slot'] for x in m.B for d in x[2]}; top=0
            for a,b in itertools.combinations([d for d in par if d['slot'] in B],2):
                if not {a['slot'],b['slot']}&A: continue
                if a['slot'] not in A: a,b=b,a
                for k in range(4):
                    for c in itertools.combinations(fod[:9],k): n+=1; top=max(top,brute(a,b,[by[i] for i in c],p['species'],g))
            assert Q[0][0]>=top-.06,(seed,p['species'],Q[0][0],top)
    assert n>5000,n
def test_turned_down():
    L=[dev('Nutcracker',5,5,OPT),dev('Nutcracker',5,5,CHARM),dev('Nutcracker',5,5,OPT)]+[dev('Dr. Teddy',1,1,fu=0) for _ in range(3)]; r=run([dev('Nutcracker',2,2)],L); s=r['steps'][0]
    q=run([dev('Nutcracker',2,2)],L,no={s['key']:[str(s['a'])]}); assert s['a'] not in(q['steps'][0]['a'],q['steps'][0]['b']) and q['steps'][0]['no']==[str(s['a'])]
if __name__=='__main__':
    import time
    bad=0
    for k,f in list(globals().items()):
        if k.startswith('test_'):
            t=time.time()
            try: f(); print('ok  ',k,round(time.time()-t,1),'s')
            except Exception as e:
                import traceback; bad+=1; print('FAIL',k); traceback.print_exc(limit=-2)
    raise SystemExit(bool(bad))
