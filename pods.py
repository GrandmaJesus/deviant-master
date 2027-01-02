"""Pods: what is working in the player's pods now, and the way to something better with the fewest fusions and the fewest failures.
Deviants in pods are kept apart from the list, so no plan of any kind can ever use them."""
import itertools, uuid
import fusion as F
import targets as T
GOAL=dict(skill=4,activity=4,good=2,nobad=True)                  # the player's own threshold (2027-01-01): 4/4 with good traits
# traits that do something for the others in the territory, whatever deviant has them
HELPS={'A World of Charm','Sweet Talk','Anti-Burnout','Dream Wild','Daydreaming','Byproduct','Leftover','Waste Not'}
OUT=14                                                           # what it counts as, in fusions, when there is nothing left to try with
LOW=.25                                                          # a line less likely than this is no plan: first get or copy what it lacks
SLOTN=('General','Type','Deviated')

def clean_goal(g):
    g={**GOAL,**(g or {})}; n=lambda k,a,b:max(a,min(b,F.num(g[k])))
    return dict(skill=n('skill',1,5),activity=n('activity',1,5),good=n('good',0,3),nobad=bool(g['nobad']))

# ---------- filling in a deviant ----------
LEVELS={r['trait']:int(r['highest_level_known']) for r in F.ROWS if r['highest_level_known']}
def check(b,L,full=False):
    """Reads what was filled in. full: it goes to the list for fusions, so its chances and the chain have to be known too.
    -> the deviant, and what is still missing as [[field, question]]"""
    M=[]; sp=' '.join(str(b.get('species') or '').split())[:80]; ty=T.type_of(F.base(sp),L) if sp else None
    if not ty: M.append(['species','Which deviant is it? Choose it from the list.'])
    for k in('skill','activity'):
        if str(b.get(k)) not in list('12345'): M.append([k,f'What is its {k} rating?'])
    tr=[]
    for n,t in enumerate(b.get('traits') or []):
        name=str(t.get('name') or '').strip()[:80]; l=str(t.get('level') or '').strip().upper()[:1]
        if not name: continue
        m=LEVELS.get(name,0)
        if m and not(l.isdigit() and 1<=int(l)<=m): M.append(['traits',f'Which level is {name}? It has levels 1 to {m}.']); l='X'
        tr.append(dict(name=name,level=l if m else ''))
    if not tr and not b.get('notraits'): M.append(['traits','Which traits does it have? Add them, or tick that it has none.'])
    fu=str(b.get('fusion') if b.get('fusion') is not None else '')
    if fu not in('0','1','2','3','Cannot be fused'):
        fu=''
        if full: M.append(['fusion','How many fusion chances does it have left?'])
    li=b.get('linked') if isinstance(b.get('linked'),bool) else None
    if full and li is None and F.num(fu)>0: M.append(['linked','Does its icon have the small chain (linked)?'])
    return dict(species=sp,type=ty or '',skill=str(b.get('skill') or ''),activity=str(b.get('activity') or ''),fusion=fu,linked=li,traits=tr,notraits=not tr and bool(b.get('notraits'))),M
def new(d): return {**d,'id':uuid.uuid4().hex[:8]}
def to_pod(d): return dict(species=d['species'],type=d['type'],skill=d['skill'],activity=d['activity'],fusion=d['fusion'],linked=bool(d.get('linked')),traits=[dict(name=t['name'],level=t['level']) for t in d['traits']],notraits=not d['traits'])

# ---------- is it good enough ----------
def kind(sp,ty,i,k,bad,nobad=True):
    """g: a good trait for this deviant or for the territory. b: one that spoils it. o: anything else"""
    if k[0] in bad: return 'b' if nobad else 'o'
    if F.never(sp,ty,i,k): return 'b'
    return 'g' if F.worth(sp,ty,i,k,bad)>=.6 or i==1 and (k[0] in HELPS or k[0].partition(' – ')[0] in HELPS) else 'o'
def state(d,g,bad):
    """-> good traits by name, what it falls short of"""
    f=F.fact({'slot':0,**d}); sp,ty=f['sp'],f['type']; bad=frozenset(bad); good=[]; no=[]; seen=set()
    for t in d['traits']:
        s=F.slot_of(t['name']); i=0 if s=='general' else 2 if s=='deviated' else 1; c=kind(sp,ty,i,F.key(t),bad) if i!=1 or s==ty else 'o'
        if c=='g': good.append(F.text(F.key(t))); seen.add(i)
        elif c=='b' and g['nobad']: no.append(f"has {F.text(F.key(t))}")
    for k in('skill','activity'):
        if F.num(d[k])<g[k]: no.insert(0,f'{k} {d[k]}, you want {g[k]}')
    if len(seen)<g['good']: no.append(f"{len(seen) or 'no'} good {'trait' if len(seen)==1 else 'traits'}, you want {g['good']}")
    return good,no
def meets(d,g,bad): return not any(t['level']=='X' for t in d['traits']) and not state(d,g,bad)[1]
def strict(sp,ty): return dict(skill=5,activity=5,good=sum(bool(z) for z in F.best_for(sp,ty)),nobad=True)
def view(c,bad):
    g=clean_goal(c.get('podgoal')); out=[]
    for p in c.get('pods',[]):
        good,no=state(p,g,bad); out.append({**p,'good':good,'short':no,'ok':not no,'missing':[q for _,q in check(p,c['deviants'],True)[1]]})
    return out,g

# ---------- the maths of one species ----------
class Maker:
    """Everything that can be tried to make one species that meets the goal. A deviant counts by what it can hand over: in each slot how many
    good, bad and other traits, so many deviants act the same and only different ones are worked out."""
    def __init__(s,sp,ty,g,L,items,bad,G,names=(),ban=(),plus=()):
        s.sp,s.ty,s.g=sp,ty,g; s.bad=frozenset(bad); ban={str(x) for x in ban}; s.ms,s.ma,s.need=g['skill'],g['activity'],g['good']; s.memo={}; s.outm={}; s.groups={}
        s.G,held=F.reserve(L,G,sp,ty); ok=lambda d:not d.get('keep') and str(d['slot']) not in ban; s.fact={d['slot']:F.fact(d) for d in L}
        par=[d for d in L if F.can_parent(d) and ok(d)]; s.A=s.pack([d for d in par if F.base(d['species'])==sp],True)
        o=[d for d in par if F.base(d['species'])!=sp and d['slot'] not in held]; o=[d for d in o if s.G.get(d['slot'],0)<F.GUARD] or o; free=[d for d in o if F.base(d['species']) not in names]
        s.B=s.pack(free or o,False)
        low=lambda d:(s.G.get(d['slot'],0),len(d['traits']),F.num(d['skill'])+F.num(d['activity'])); P=[]
        for d in sorted(L,key=low):
            b=F.base(d['species'])
            if not ok(d) or not F.can_fodder(d) or F.num(d['fusion']) or s.G.get(d['slot'],0)>=F.GUARD or b!=sp and b in names or F.own_score(d,s.bad)>=45: continue
            P.append((d['slot'],s.vec(s.fact[d['slot']]),b,.002+.002*s.G.get(d['slot'],0)+.006*bool(d['traits']),False))
        for d in F.extra(L,s.G,{sp,*names}):
            if ok(d): P.append((d['slot'],s.vec(s.fact[d['slot']]),F.base(d['species']),.008+.002*s.G.get(d['slot'],0),True))
        s.rare={}
        for i in items:
            if F.num(i['count'])<1 or str(i['id']) in ban: continue
            f=F.item_fact(i); v=s.vec(f); s.fact[i['id']]=f; r=s.G.get(i['id'],0)
            if r>=F.GUARD: s.rare[i['id']]=v
            P+=[(i['id'],v,None,.01+.004*r,False)]*min(3,F.num(i['count']))
        P+=[(f'+{n}',v,None,0,False) for n,v in enumerate(plus)]
        s.pool=[z for z in P if not any(x[1] for x in z[1][0])]  # never fodder with a bad trait
    def without(s,ids):
        """The same, with some of the fodder used up"""
        q=Maker.__new__(Maker); q.__dict__.update(s.__dict__); q.memo={}; q.outm={}; q.groups={}; ids=list(ids); q.pool=[]
        for z in s.pool:
            if z[0] in ids: ids.remove(z[0])
            else: q.pool.append(z)
        return q
    def vec(s,f):
        c=[]
        for i in range(3):
            n=[0,0,0]
            for k in F.gives(f,i,s.ty,s.sp): n['gbo'.index(kind(s.sp,s.ty,i,k,s.bad,s.g['nobad']))]+=1
            c.append(tuple(n))
        return tuple(c),F.bare(f),f['sp']==s.sp
    def pack(s,D,same):
        """[(what it hands over, skill, activity), species, [deviants]], the ones that hurt least to use first"""
        q={}
        for d in sorted(D,key=lambda d:(s.G.get(d['slot'],0),d['slot'])): q.setdefault((s.vec(s.fact[d['slot']]),F.num(d['skill']),F.num(d['activity']),F.base(d['species']) if not same else s.sp),[]).append(d)
        return [[k[:3],k[3],v] for k,v in q.items()]
    def stock(s,other):
        """Kinds of fodder next to a parent of another species, cheapest first. Its own kind would only raise the wrong baby."""
        if other not in s.groups:
            q={}
            for z in s.pool:
                c,bare,same=z[1]
                if other and z[2]==other or not(bare or any(x[0] for x in c)) or same and not other and not bare and not any(x[0] for x in c): continue
                q.setdefault((c,bare,same and bool(other),z[4],z[0] in s.rare),[]).append(z)
            R=sorted(q.values(),key=lambda Z:(-sum(x[0]>0 for x in Z[0][1][0]),sum(x[2] for x in Z[0][1][0]),Z[0][3])); B=[Z for Z in R if Z[0][1][1]]
            s.groups[other]=[Z[:3] for Z in B+[Z for Z in R if not Z[0][1][1]][:9]]
        return s.groups[other]
    def slots(s,a,b,fo):
        """Chance of a good, a bad, another or no trait in each slot"""
        V=(a,b,*fo); c=sum(f[1] for f in fo); out=[]
        for i in range(3):
            g=b_=o=0
            for v in V: x=v[0][i]; g+=x[0]; b_+=x[1]; o+=x[2]
            n=g+b_+o
            if not n: out.append((0,0,0,1))
            else: m=min(.8,.5+.1*c) if n==1 else 1; out.append((g/n*m,b_/n*m,o/n*m,1-m))
        return out
    def species(s,b,fo): return 1 if b[2] else (n:=1+sum(f[2] for f in fo))/(n+1)
    def enough(s,Z):
        w=[1,0,0,0]                                              # chance of 0, 1, 2, 3 good ones and nothing bad
        for g,b,o,e in Z: w=[w[0]*(o+e)]+[w[j]*(o+e)+w[j-1]*g for j in(1,2,3)]
        return sum(w[s.need:])
    def traits(s,a,b,other):
        """The best fodder for this pair. Ratings do not depend on it. -> chance without the ratings, fodder"""
        k=(a,b,other)
        if k in s.memo: return s.memo[k]
        H=s.stock(other); top=None
        for m in range(4):
            for ix in itertools.combinations_with_replacement(range(len(H)),m):
                if m>1 and any(ix.count(i)>len(H[i]) for i in set(ix)): continue
                c=[H[i][ix[:j].count(i)] for j,i in enumerate(ix)]; fo=[z[1] for z in c]; Z=s.slots(a,b,fo)
                if any(z[4] for z in c) and not any(sum(v[0][i][0]+v[0][i][1]+v[0][i][2] for v in(a,b,*fo))==1 and Z[i][0] for i in range(3)): continue      # a chance is only spent on a lone good trait
                if any(z[0] in s.rare and any(k and (Z[i][3]<1 and sum(k_)/max(1,sum(sum(v[0][i]) for v in(a,b,*fo)))*(1-Z[i][3]))<F.SAFE for i,k_ in enumerate(z[1][0]) for k in[sum(k_)]) for z in c): continue      # a rare item is not for gambling: its own trait has to be likely
                q=s.species(b,fo); p=q*s.enough(Z); v=p+.02*q*sum(z[0]-z[1] for z in Z)-sum(z[3] for z in c)
                if top is None or v>top[0]+1e-9: top=(v,p,c)
        s.memo[k]=top[1:]; return top[1:]
    def rate(s,x,y): return sum(F.skill(x[1],y[1])[0][s.ms:])*sum(F.activity(x[2],y[2])[s.ma:])
    def chance(s,x,y,other): return s.traits(x[0],y[0],other)[0]*s.rate(x,y) if s.rate(x,y) else 0
    def outcomes(s,x,y,other):
        """Babies of the species that do not meet the goal yet, as [(chance, what it is)]"""
        k=(x,y,other)
        if k in s.outm: return s.outm[k]
        _,c=s.traits(x[0],y[0],other); fo=[z[1] for z in c]; Z=s.slots(x[0],y[0],fo); q=s.species(y[0],fo); S=F.skill(x[1],y[1])[0]; A=F.activity(x[2],y[2]); out=[]
        one=((1,0,0),(0,1,0),(0,0,1),(0,0,0))
        for ix in itertools.product(range(4),repeat=3):
            p=q*Z[0][ix[0]]*Z[1][ix[1]]*Z[2][ix[2]]
            if p<1e-6: continue
            v=(tuple(one[i] for i in ix),ix==(3,3,3),True); fine=1 not in ix and ix.count(0)>=s.need
            out+=[(p*S[i]*A[j],(v,i,j)) for i in range(1,6) for j in range(1,6) if S[i]*A[j]>0 and not(fine and i>=s.ms and j>=s.ma)]
        s.outm[k]=sorted(out,key=lambda z:-z[0]); return s.outm[k]
    def hope(s,x): return min(x[1],s.ms)+min(x[2],s.ma)+1.5*sum(z[0]>0 for z in x[0][0])-1.5*sum(z[1]>0 for z in x[0][0])
    def pairs(s):
        """Every first fusion as (chance, parent, other parent, species of the other when it is another)"""
        out=[(s.chance(x[0],y[0],None),x,y,None) for x,y in itertools.combinations_with_replacement(s.A,2) if x is not y or len(x[2])>1]
        quick=sorted(((s.rate(x[0],y[0])*(1+s.hope(y[0])),n,x,y) for n,(x,y) in enumerate(itertools.product(s.A,s.B))),key=lambda z:(-z[0],z[1]))[:45]
        return sorted(out+[(s.chance(x[0],y[0],y[1]),x,y,y[1]) for _,_,x,y in quick],key=lambda z:-z[0])
    def solve(s):
        """The line that costs least: every fusion counts one, and every one that leaves nothing to go on with counts one more.
        -> cost, [(chance, x, y, other)] for the first step, or None"""
        Q=s.all=s.pairs()
        if not Q: return None
        def rest(used):
            ps=[]; u=dict(used)
            for p,x,y,o in Q:
                if p<=0 or len(ps)>5: break
                if all(len(z[2])-u.get(id(z),0)>=1+(x is y) for z in(x,y)):
                    ps.append(p)
                    for z in(x,y): u[id(z)]=u.get(id(z),0)+1
            j=OUT
            for p in reversed(ps): j=1+(1-p)*(1+j)
            return j
        mates=sorted([[x,None] for x in s.A]+[[y,y[1]] for y in s.B],key=lambda z:-s.hope(z[0][0]))[:30]; s.W={}
        def onward(b,u,j0,d):
            """The best next fusion for a baby -> cost, partner"""
            k=(b,u,d)
            if k in s.W: return s.W[k]
            left=dict(u); R=[(s.chance(b,m[0][0],m[1]),n) for n,m in enumerate(mates) if len(m[0][2])>left.get(id(m[0]),0)]; R.sort(key=lambda z:(-z[0],z[1])); best=(99,None)
            for p,n in R[:8] if d==1 else R[:4]+sorted(R[4:],key=lambda z:z[1])[:3]:
                m=mates[n]; c=1+(1-p)*(1+j0) if d==1 else s.cost(b,m[0][0],m[1],p,j0,lambda o:onward(o,u,j0,d-1)[0])
                if c<best[0]-1e-9: best=(c,m)
            s.W[k]=best; return best
        s.onward=onward
        def first(z,d):
            p,x,y,o=z; u={}
            for v in(x,y): u[id(v)]=u.get(id(v),0)+1
            u=tuple(sorted(u.items())); j0=rest(u); return s.cost(x[0],y[0],o,p,j0,lambda b:onward(b,u,j0,d)[0]),z,u,j0,d
        H=sorted(Q,key=lambda z:-(s.hope(z[1][0])+s.hope(z[2][0])))[:10]; C=Q[:10]+[z for z in H if not any(z is q for q in Q[:10])]
        two=sorted((first(z,1) for z in C),key=lambda z:z[0])
        if two[0][0]>3: two=sorted(two+[first(z[1],2) for z in two[:5]],key=lambda z:z[0])      # only look three fusions ahead when two are not enough
        return two[0]
    def cost(s,x,y,o,p,j0,f):
        c=1; left=1-p
        for q,b in s.outcomes(x,y,o)[:60]: c+=q*min(1+j0,f(b)); left-=q
        return c+max(0,left)*(1+j0)

# ---------- the plan ----------
def line(m,best,pid,at,by,bad):
    """The steps of the chosen line with real deviants, and the chance that it gets there within them"""
    _,(p,x,y,o),u,j0,d=best; used=[]; out=[]; facts=m.fact; a=x[2][0]; b=next(z for z in y[2] if z is not a); va,vb=x[0],y[0]; done=0; go=1
    while True:
        left=m if not used else m.without(used); _,c=left.traits(va[0],vb[0],o); got=[z[0] for z in c]; fo=[z[1] for z in c]
        Z=m.slots(va[0],vb[0],fo); sp=m.species(vb[0],fo); p=sp*m.enough(Z)*m.rate(va,vb); det=F.detail(a,b,[facts[i] for i in got],bad); used+=got; n=at+len(out)+1; s=dict(a=a['slot'],b=b['slot'],fodder=got,key=f'{pid}:{len(out)}',no=[],cross=o or '',goal_p=p,aim_chance=p); out.append({**s,**det}); done+=go*p
        if p>=.5 or len(out)>d: break
        W=[(q*(1+j0-w[0]),q,v,w) for q,v in left.outcomes(va,vb,o)[:60] for w in[m.onward(v,u,j0,d-len(out)+1)] if w[1] and w[0]<1+j0]
        if not W: break
        gain,q,v,w=max(W,key=lambda z:z[0]); take=next((z for z in w[1][0][2] if str(z['slot']) not in {str(k) for s in out for k in(s['a'],s['b'])}),None)
        if gain<.05 or not take: break
        reach=sum(z[1] for z in W if z[3][0]<=w[0]+1e-9); baby=next(z for z in det['babies'] if z['species']==m.sp); tr=[]
        for i,x3 in enumerate(v[0][0]):
            if sum(x3): c3='gbo'[x3.index(1)]; t=next((t for t in baby['slots'][i] if t['name'] and t['p']>0 and kind(m.sp,m.ty,i,(t['name'],t['level']),m.bad,m.g['nobad'])==c3),None); tr+=[dict(name=t['name'],level=t['level'])] if t else []
        a=dict(slot=f'baby{n}',species=m.sp,type=m.ty,skill=str(v[1]),activity=str(v[2]),fusion='1',traits=tr); facts[a['slot']]=F.fact(a); by[a['slot']]=a
        out[-1].update(aim=dict(species=m.sp,skill=a['skill'],activity=a['activity'],traits=[F.text(F.key(t)) for t in tr]),aim_chance=min(1,p+reach),step_to=True); go*=min(1,reach); va=v; b,vb,o=take,w[1][0][0],w[1][1]
    for s in out:
        good=sorted({t['trait'] for z in s['babies'] if z['species']==m.sp for i,q in enumerate(z['slots']) for t in q if t['name'] and t['p']>0 and kind(m.sp,m.ty,i,(t['name'],t['level']),m.bad)=='g'})
        s['pod']=dict(id=pid,skill=m.ms,activity=m.ma,need=m.need,good=good,nobad=m.g['nobad']); s.setdefault('aim',dict(species=m.sp,skill=str(m.ms),activity=str(m.ma),traits=good[:m.need]))
    return out,min(1,done)

def advice(m,L,items,bad,G,better=False):
    """What one more of something would do for this species, worked out by adding it and looking again. -> [{kind, what, ...}]"""
    sp,ty,g=m.sp,m.ty,m.g; Q=m.all if hasattr(m,'all') else m.pairs(); now=Q[0][0] if Q else 0; out=[]; B=F.best_for(sp,ty); src={i['trait']:i for i in items}; none=((0,0,0),)*3
    par=[[((none,True,True),max(4,m.ms),max(4,m.ma)),sp,[dict(slot='+p')]*2]]
    def option(i):
        """The trait to go for in this slot: the best one that can be copied, else the best one there is"""
        R=[]
        for j,(n,l) in enumerate(B[i]):
            own=[d for d in L if any(T.fits(t,n,l) for t in d['traits'])]; ch=[d for d in own if F.can_parent(d) and not d.get('keep')]; R.append((not ch,j,n,l,len(own),len(ch),T.count(L,items,n,l,G)[1]))
        if not R: return None
        no,j,n,l,own,ch,use=min(R); it=src.get(n) if i==2 else None
        return dict(kind='get' if no else 'copy',what=F.text((n,l)),slot=(SLOTN[i] if i!=1 else ty),have=own,chances=ch,usable=use,source=it['name'] if it else '',other=[F.text(k) for k in B[i] if tuple(k)!=(n,l)][:3])
    def again(plus=(),parent=False):
        q=m.without(()); q.pool=m.pool+[(f'+{n}',v,None,0,False) for n,v in enumerate(plus)]; top=0
        if parent: C=[(x,par[0],None) for x in m.A+par]+[(par[0],y,y[1]) for y in m.B[:12]]
        else: C=[z[1:] for z in Q[:6]]+[z[1:] for z in sorted(Q,key=lambda z:-m.rate(z[1][0],z[2][0])*(1+m.hope(z[1][0])+m.hope(z[2][0])))[:6]]
        for x,y,o in C: top=max(top,q.chance(x[0],y[0],o))
        return top
    V=[((tuple((1,0,0) if k==i else (0,0,0) for k in range(3))),False,False) for i in range(3)]; O=[option(i) for i in range(3)]
    if not m.A: out.append(dict(kind='parent',what=f'{sp} with a fusion chance'+(f', {g["skill"]}/{g["activity"]} or better if you can' if g['skill']>1 else ''),before=now,after=again(parent=True),must=True))
    elif not any(m.rate(x[0],y[0])>=.1 for _,x,y,_ in Q) or not now:
        for k,i,t in(('skill',1,m.ms),('activity',2,m.ma)):
            if not any(z[0][i]>=t for z in m.A+m.B): out.append(dict(kind='parent',what=f'Any deviant with a fusion chance and {k} {t} or higher, best of all a {sp}',before=now,after=again(parent=True),must=True))
    for i,o in enumerate(O):
        if o:
            p=again([V[i]])
            if p>now+.01: out.append({**o,'before':now,'after':p})
    if not any(z['kind']!='parent' for z in out) and now<.5:     # one more is not enough: all of it is needed together
        p=again([V[i] for i in range(3) if O[i]]); have=lambda i:any(x[0][0][0][i][0] for x in m.A+m.B) or any(z[1][0][i][0] for z in m.pool); k=[i for i in range(3) if O[i] and not have(i)]
        out+=[{**O[i],'before':now,'after':max(now,p),'must':True} for i in(k if g['good'] else [])]
    if m.A and not any(z['kind']=='parent' for z in out):
        p=again(parent=True)
        if p>now+.05: out.append(dict(kind='parent',what=f'{sp} {max(4,m.ms)}/{max(4,m.ma)} or better with a fusion chance',before=now,after=p))
    full=again([V[i] for i in range(3) if any(z.get('what')==(O[i] or {}).get('what') for z in out)]*2,any(z['kind']=='parent' for z in out)) if out else now
    return [{**z,'species':sp,'better':better,'full':max(now,full)} for z in out]

def plan(pods,goal,L,items,bad,G,R,tell=lambda p:None,no=None):
    """Down the list, one pod at a time: first what can be swapped now, then the lines of the same species, then the 50/50 ones with what is left.
    What is still out of reach is told with what it needs."""
    g=clean_goal(goal); NO={str(k):[str(x) for x in v] for k,v in (no or {}).items()}; live=[dict(d) for d in L]; stock=[dict(i) for i in items]; by={d['slot']:d for d in live}; bad=frozenset(bad)
    row=[dict(id=p['id'],species=F.base(p['species']),status='ok' if meets(p,g,bad) else '') for p in pods]; P={p['id']:{'slot':0,**p} for p in pods}; steps=[]; tips=[]; todo=[]; taken=set()
    val=lambda d:(F.own_score(d,bad),F.num(d['skill'])+F.num(d['activity']))
    for r in row:                                                # 1. nothing to fuse: a better one is in the list
        if r['status']: continue
        C=[d for d in L if F.base(d['species'])==r['species'] and d['slot'] not in taken and meets(d,g,bad)]
        if C: d=max(C,key=val); taken.add(d['slot']); r.update(status='swap',slot=d['slot'])
        else: todo.append(r)
    live=[d for d in live if d['slot'] not in taken]; total=max(1,len(todo)*2); k=0; wait=[]
    def make(r):
        names={q['species'] for q in row if q['status'] not in('ok','swap')}-{r['species']}; ban={x for key,v in NO.items() if key.startswith(r['id']+':') for x in v}
        return Maker(r['species'],P[r['id']]['type'],g,live,stock,bad,G,names,ban)
    def keep(r,m,b):
        S,t=line(m,b,r['id'],len(steps),by,bad)
        if t<LOW and m.all[0][0]>t: S,t=line(m,(0,m.all[0],(),OUT,0),r['id'],len(steps),by,bad)      # the long way is not good enough, but one fusion may be
        r['best']=t
        if t<LOW: return False
        for s in S: s['no']=sorted(NO.get(s['key'],()))
        x=max((z[0] for z in m.all if z[3]),default=0); y=max((z[0] for z in m.all if not z[3]),default=0); cross=any(s['cross'] for s in S); r.update(status='gamble' if cross else 'fuse',first=len(steps),n=len(S),total=t,same=y,mixed=x); steps.extend(S)
        fo=[f for s in S for f in s['fodder']]; pa={s[k] for s in S for k in('a','b')}; live[:]=[d for d in live if d['slot'] not in fo and d['slot'] not in pa]
        for i in stock: i['count']=max(0,F.num(i['count'])-fo.count(i['id']))
        return True
    for r in todo:                                               # 2. lines of its own species; a mixed one waits until those have what they need
        m=make(r); b=m.solve(); k+=1; tell(k/total)
        if b and b[1][3] is None and keep(r,m,b): pass
        else: wait.append(r); continue
        if r['total']<.8: tips+=advice(m,L,stock,bad,G)
    for r in wait:                                               # 3. what is left: mixed pairs, or a list of what to get
        m=make(r); b=m.solve(); k+=1; tell(min(.97,k/total)); ok=bool(b) and keep(r,m,b)
        if not ok: r['status']='stuck'
        A=advice(m,L,stock,bad,G); tips+=A; r['need']=A; r['with']=max([z['full'] for z in A] or [0])
    for r in row:                                                # better for now: one that can never be a parent again costs no fusion
        if r['status'] in('ok','swap'): continue
        C=[d for d in live if F.base(d['species'])==r['species'] and d['slot'] not in taken and (not F.can_parent(d) or r['status']=='stuck') and not any(t['level']=='X' for t in d['traits']) and val(d)[0]>val(P[r['id']])[0]+8 and val(d)[1]>=val(P[r['id']])[1]]
        if C: d=max(C,key=val); taken.add(d['slot']); r['fornow']=d['slot']
    if not tips:                                                 # everything is good enough: what would make even better ones
        seen=set()
        for r in sorted(row,key=lambda r:val(P[r['id']])):
            p=P[r['id']]; h=strict(r['species'],p['type'])
            if r['species'] in seen or len(seen)>3 or meets(p,h,bad): continue
            seen.add(r['species']); tips+=advice(Maker(r['species'],p['type'],h,live,stock,bad,G),L,stock,bad,G,True)
    q={}
    for t in tips:                                               # one line for each thing, whatever deviants it is for
        z=q.setdefault((t['kind'],t['what']),{**t,'for':[],'gain':0}); z['gain']+=max(.01,t['after']-t['before'])+(.5 if t.get('must') else 0); z['must']=z.get('must') or t.get('must')
        if t['species'] not in z['for']: z['for'].append(t['species'])
        if t['after']-t['before']>z['after']-z['before']: z.update(before=t['before'],after=t['after'])
    tips=sorted(q.values(),key=lambda z:-z['gain'])
    return dict(pods=row,goal=g,steps=steps,tips=tips[:12],chain=True,lines=[],shop=[],wanted=[],left=[],species='')
