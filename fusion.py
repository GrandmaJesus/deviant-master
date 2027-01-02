"""Fusion odds and suggestions. The rules come from the player and a community calculator, not from the game's makers."""
import csv, os, itertools
from functools import lru_cache
HERE=os.path.dirname(os.path.abspath(__file__))
ROWS=list(csv.DictReader(open(os.path.join(HERE,'known_traits.csv'),encoding='utf-8-sig')))
GUARD=4                                                          # rank S and up is never fodder
TYPES=('Combat','Crafting','Territory')
SLOT={}
for r in ROWS:
    k=r['category'].split(' ')[0]
    if k in('General','Special'): SLOT.setdefault(r['trait'],'general')
    elif k in TYPES: SLOT.setdefault(r['trait'],k)
    elif k=='Deviated': SLOT.setdefault(r['trait'],'deviated')
SLOT.update({'Daydreaming':'Territory','Employee No. H37 – Submarine Attitude':'Territory'})     # seen from the trait icons
# variants whose own trait fills the type slot, from the best-in-slot tabs of the guide; every other variant trait is general. Elegant Purple is
# proven by the player's own Nutcracker: it has Growing Pains in the general slot next to it.
OWN_TYPED={'Territory':{'Director Fox':'Vacation','Extradimensional Cat':'Heavy Ginger|Moonlit Jewels','Fetch-A-Lot Bunny':'Alice|Dark Rebel','Growshroom':'Green Touch','Nutcracker':'Silver Gentleman|Admiral|Christmas|Lights and Shadows|Diamond Duke|Elegant Purple|Ocean Blue|Sugar Guard','The Digby Boy':'Prism|Pure Gold'},
 'Crafting':{'Gingerbread House':'Oceanic Cottage','Snow Globe':'Sunken Treasure|Shipwreck Treasure','Space Turner':'Water Cube'},
 'Combat':{"Butterfly's Emissary":'Glistening Blue|Glistering Blue|Starry Night','By-the-Wind':'Lunar Oracle','Dr. Teddy':'Guardian Block','Enchanting Void':'Starfall Inversion','Festering Gel':'Lunar Oracle|Marine Star|Spring Rose','Invincible Sun':'Starfall Inversion',"Lonewolf's Whisper":'Lunar Oracle','Mini Feaster':'Starfall Inversion','Mini Wonder':'Starfall Inversion','Mr. Wish':'Penguin Hope|Mr. Wishmonmon','Mr. Wishmonmon':'Mr. Wishmonmon','Polar Jelly':'Starfall Inversion','Pyro Dino':'Lunar Oracle','Shattered Maiden':'Sailor Suit','Snowsprite':'Lunar Oracle','Voodoo Doll':'Starfall Inversion','Whalepup':"Don't Get Wet",'Zeno-Purifier':'Lunar Oracle'}}
for _t,_d in OWN_TYPED.items():
    for _s,_v in _d.items():
        for _n in _v.split('|'):
            SLOT[f'{_s} – {_n}']=_t
            if _n not in('Lunar Oracle','Starfall Inversion'): SLOT[_n]=_t      # those two are on many species, and general on some
SLOT.update({'Imperfect Endless Motion':'Territory','Woodland Spirit':'Territory','Water Dormancy':'Territory','Weakspot Master':'Combat','Praise the Moon':'Combat','Praise the Sun':'Combat','Starry Sky':'Combat'})
BAD=[r['trait'] for r in ROWS if 'negative' in r['category'] and r['trait'] not in('Heartthrob','Snooze Aficionado')]
ITEMS=[(r['effect_or_variant'].split('.')[0].replace('From ','').replace('any ','').strip(),r['trait']) for r in ROWS if r['category']=='Deviated']
SPECIES=[(r['species'],r['type']) for r in csv.DictReader(open(os.path.join(HERE,'known_species.csv'),encoding='utf-8-sig'))]
VARIANT={r['variant']:r['species'] for r in csv.DictReader(open(os.path.join(HERE,'variants.csv'),encoding='utf-8-sig'))}      # event and Chaos versions count as their normal species
ANIMALS={'Bear','Leopard','Boar','Deer or Goat','Capybara','Wolf','Crocodile','Polar Bear','Buffalo'}

def slot_of(name):
    """general, deviated, or the type a trait belongs to"""
    return SLOT.get(name) or SLOT.get(name.partition(' – ')[0]) or 'general'
def base(s): b=s.partition(' – ')[0]; return VARIANT.get(b,b)
def key(t): return (t['name'],t['level'])
def text(k): return ' '.join(x for x in k if x)

def fact(d):
    """What matters about a deviant in a fusion."""
    g=[];ty=[];dv=[]
    for t in d['traits']: s=slot_of(t['name']); (g if s=='general' else dv if s=='deviated' else ty).append((key(t),s))
    return dict(id=d['slot'],sp=base(d['species']),type=d['type'],general=tuple(k for k,_ in g),typed=tuple(ty),deviated=tuple(k for k,_ in dv),item=False)
def item_fact(i):
    two=i['kind']=='mutagen'; k=((i['trait'],''),)*(2 if two else 1)
    return dict(id=i['id'],sp=None,type=None,general=k if two else (),typed=(),deviated=() if two else k,item=True)

@lru_cache(None)
def roll(parents,fodder,clean):
    """Chance of each trait in one slot. parents/fodder: the traits they bring; clean: how many fodder deviants have no traits at all. They help a lone trait just as much when it comes from fodder (the player, 2027-01-01)."""
    src=parents+fodder; n=len(src)
    if not n: return {None:1.0}
    if n==1: p=min(.8,.5+.1*clean); return {src[0]:p,None:1-p}
    out={}
    for s in src: out[s]=out.get(s,0)+1/n
    return out

SAFE=.8                                                          # a rare item is only spent when its trait is at least this likely
def careful(a,b,fod,grade,asked=()):
    """False when this would gamble a rare item (rank S and up, like the clock): it can only be fodder, so it is gone whatever comes out.
    asked: traits the player asked for by name; going for those is their own choice."""
    for f in fod:
        if f['item'] and grade.get(f['id'],0)>=GUARD and (f['general'] or f['deviated'])[0][0] not in asked:
            k=(f['general'] or f['deviated'])[0]; i=0 if f['general'] else 2
            if sum(p*slots(a,b,fod,a['type'] if s==a['sp'] else b['type'],s)[i].get(k,0) for s,p in species_odds(a,b,fod).items())<SAFE-1e-9: return False
    return True
def species_odds(a,b,fod):
    if a['sp']==b['sp']: return {a['sp']:1.0}
    na=1+sum(f['sp']==a['sp'] for f in fod); nb=1+sum(f['sp']==b['sp'] for f in fod); return {a['sp']:na/(na+nb),b['sp']:nb/(na+nb)}
def bare(f): return not f['item'] and not(f['general'] or f['typed'] or f['deviated'])     # clean: no traits whatsoever, whatever slot is rolled (the player, 2027-01-01)
VARIANTS={r['trait'] for r in ROWS if r['category']=='Variant'}-{'Infrasonic Illusion'}     # that one is on many species
@lru_cache(None)
def special(name):
    """A variant's own trait, like Sweet Talk – Silver Gentleman. It only ever goes to a baby of the species that carries it (the player and the game's fusion screen, 2027-01-01)."""
    return ' – ' in name or name in VARIANTS
def gives(d,i,ty,sp):
    """The traits a deviant or item can hand to a baby of this type and species in one slot. sp '-': a stand-in for whatever is needed"""
    z=d['general'] if i==0 else tuple(k for k,t in d['typed'] if t==ty) if i==1 else d['deviated']
    return z if d['item'] or d['sp'] in(sp,'-') else tuple(k for k in z if not special(k[0]))
def slots(a,b,fod,ty,sp):
    """general, type and deviated rolls for a baby of this type and species; what it cannot have drops out"""
    out=[]
    for i in range(3):
        g=lambda d:gives(d,i,ty,sp)
        out.append(roll(g(a)+g(b),tuple(x for d in fod for x in g(d)),sum(map(bare,fod))))
    return out

@lru_cache(None)
def activity(a,b):
    r=[0]*6
    for p in(a,b): r[p]+=.45; r[min(5,p+1)]+=.05
    return tuple(r)
@lru_cache(None)
def skill(a,b):
    """-> odds, known. Known when exactly one parent has a 5; otherwise the same pattern is assumed."""
    h,l=max(a,b),min(a,b); r=[0]*6; r[h]+=.5; r[l]+=.4; r[max(1,h-1)]+=.09; r[max(1,h-2)]+=.01
    return tuple(r),h==5 and l in(1,3,4)

def num(v): return int(v) if str(v).isdigit() else 0
# a linked deviant (chain on its icon) can show a fusion chance, but the game does not accept it as a parent
def can_parent(d): return num(d['fusion'])>0 and not d.get('linked') and num(d['skill']) and num(d['activity'])
def can_fodder(d): return d['fusion']!='Cannot be fused'

def suggest(deviants,items,goal,bad,limit=25,grade={}):
    """goal: species, parent, traits [[name, level or '']], skill, activity, nobad, spare [slots never to use]"""
    bad=set(bad); want={}
    for n,l in goal.get('traits',[]):
        s=slot_of(n); s='typed' if s in TYPES else s
        if s in want: raise ValueError(f'{want[s][0]} and {n} use the same trait slot, so a baby can only have one of them.')
        want[s]=(n,l)
    wt=slot_of(want['typed'][0]) if 'typed' in want else None; nobad=goal.get('nobad',True); sp=goal.get('species') or ''
    ms,ma=num(goal.get('skill') or 1),num(goal.get('activity') or 1); spare=set(goal.get('spare',[])); by={d['slot']:d for d in deviants}
    F={d['slot']:fact(d) for d in deviants}; order=('general','typed','deviated')
    @lru_cache(None)
    def good(dist,i):
        w=want.get(order[i])
        if w: return sum(p for k,p in dist if k and k[0]==w[0] and (not w[1] or k[1]==w[1]))
        return sum(p for k,p in dist if not(nobad and k and k[0] in bad))
    def chance(a,b,fod):
        t=0
        for s,p in species_odds(a,b,fod).items():
            if sp and s!=sp: continue
            ty=a['type'] if s==a['sp'] else b['type']
            if wt and wt!=ty: continue
            for i,r in enumerate(slots(a,b,fod,ty,s)): p*=good(tuple(r.items()),i)
            t+=p
        return t
    def rate(x,y):
        return sum(skill(num(x['skill']),num(y['skill']))[0][ms:])*sum(activity(num(x['activity']),num(y['activity']))[ma:])
    def value(d):                                                # how much it would hurt to use this one up
        return 2*grade.get(d['slot'],0)+num(d['skill'])+num(d['activity'])+6*(num(d['fusion'])>0)+3*sum(t['name'] not in bad for t in d['traits'])+4*(base(d['species'])!=d['species'])
    if by.get(goal.get('parent'),{}).get('keep'): raise ValueError('That deviant is locked. Unlock it in your list first.')
    P=[d for d in deviants if can_parent(d) and d['slot'] not in spare and not d.get('keep')]; lock=by.get(goal.get('parent'))
    if lock and lock.get('linked'): raise ValueError('That deviant is linked, so it cannot be a parent.')
    if goal.get('parent') and (not lock or not can_parent(lock)): raise ValueError('That deviant has no fusion chance left, so it cannot be a parent.')
    if sp:
        h=reserve(deviants,grade,sp,next((d['type'] for d in deviants if F[d['slot']]['sp']==sp),''),{w[0] for w in want.values()})[1]; Q=[d for d in P if d['slot'] not in h or F[d['slot']]['sp']==sp or d is lock]; P=Q if len(Q)>1 else P
    pairs=[(lock,y) for y in P if y is not lock] if lock else list(itertools.combinations(P,2))
    if sp: pairs=[(x,y) for x,y in pairs if sp in(F[x['slot']]['sp'],F[y['slot']]['sp'])]
    sig=lambda d:(F[d['slot']]['sp'],d['skill'],d['activity'],F[d['slot']]['general'],F[d['slot']]['typed'],F[d['slot']]['deviated']); seen={}
    for x,y in sorted(pairs,key=lambda p:value(p[0])+value(p[1])): seen.setdefault(tuple(sorted((sig(x),sig(y)),key=str)),(x,y))
    pool=sorted((d for d in deviants if can_fodder(d) and d['slot'] not in spare and d is not lock and not d.get('keep') and grade.get(d['slot'],0)<GUARD),key=value)
    stock=[(i,item_fact(i)) for i in items if num(i['count'])>0 and i['id'] not in spare]
    def groups(x,y):
        """Fodder that acts the same is grouped, cheapest first; only groups that can help are kept."""
        A,B=F[x['slot']]['sp'],F[y['slot']]['sp']; g={}
        for d in pool:
            if d is x or d is y: continue
            f=F[d['slot']]; k=(f['sp'] if f['sp'] in(A,B) else '',f['general'],f['typed'],f['deviated'])
            has=[t for t in f['general']+tuple(q for q,_ in f['typed'])+f['deviated']]
            if any(t[0] not in {w[0] for w in want.values()} for t in has): continue        # its trait would only compete
            if len(g.setdefault(k,[]))<3: g[k].append((d,f))
        out=list(g.values())
        for i,f in stock:
            if i['trait'] in {w[0] for w in want.values()}: out.append([(i,f)]*min(3,num(i['count'])))
        return out
    def cost(c): return sum(value(d) if 'slot' in d else 3 for d,_ in c)
    def best(x,y):
        A,B=F[x['slot']],F[y['slot']]; G=groups(x,y); top=(chance(A,B,()),0,()); n=len(G)
        for m in(1,2,3):
            for idx in itertools.combinations_with_replacement(range(n),m):
                if any(idx.count(i)>len(G[i]) for i in set(idx)): continue
                c=[]; cnt={}
                for i in idx: c.append(G[i][cnt.get(i,0)]); cnt[i]=cnt.get(i,0)+1
                if not careful(A,B,tuple(f for _,f in c),grade,{w[0] for w in want.values()}): continue
                p=chance(A,B,tuple(f for _,f in c)); k=cost(c)
                if p>top[0]+1e-9 or p>top[0]-1e-9 and k<top[1]: top=(p,k,tuple(c))
        return top
    # quick look first: how good can each pair get with three ideal helpers?
    def ideal(x,y):
        A,B=F[x['slot']],F[y['slot']]; r=[]
        for s in {A['sp'],B['sp'],None}:
            blank=dict(id=0,sp=s,type=None,general=(),typed=(),deviated=(),item=False); full={**blank}
            for q,w in want.items(): v=(w[0],w[1]); full[q]=((v,wt),) if q=='typed' else (v,)
            for m in range(4): r.append(chance(A,B,(full,)*m+(blank,)*(3-m)))
        return max(r)*rate(x,y)
    ranked=sorted(((ideal(x,y),-value(x)-value(y),n) for n,(x,y) in enumerate(seen.values())),reverse=True); L=list(seen.values()); res=[]
    for u,_,n in ranked[:400]:
        if u<=0 or len(res)>=limit and u<=sorted((r[0] for r in res),reverse=True)[limit-1]-1e-9: continue
        x,y=L[n]; p,k,c=best(x,y); t=p*rate(x,y)
        if t>0: res.append((t,-k-value(x)-value(y),x,y,c))
        if len(res)>=limit*4: break
    res.sort(key=lambda r:(-round(r[0],6),-r[1])); out=[]
    for t,_,x,y,c in res[:limit]: out.append(dict(chance=t,a=x['slot'],b=y['slot'],fodder=[d['slot'] if 'slot' in d else d['id'] for d,_ in c],**detail(x,y,[f for _,f in c],bad)))
    return out

def detail(x,y,fod,bad=()):
    """Every chance for one fusion."""
    a,b=fact(x),fact(y); s,known=skill(num(x['skill']),num(y['skill'])); r=[]; plain=species_odds(a,b,())     # was: the chance without the fodder
    for n,p in sorted(species_odds(a,b,fod).items(),key=lambda z:-z[1]):
        ty=a['type'] if n==a['sp'] else b['type']; g=slots(a,b,fod,ty,n); g0=slots(a,b,(),ty,n)
        r.append(dict(species=n,type=ty,p=p,was=plain.get(n,0),slots=[[dict(trait=text(k) if k else 'No trait',name=k[0] if k else '',level=k[1] if k else '',bad=bool(k and k[0] in bad),fit='' if not k else 'best' if listed(n,ty,i,k) else 'never' if never(n,ty,i,k) else '',p=q,was=z0.get(k,0)) for k,q in sorted(z.items(),key=lambda v:-v[1])] for i,(z,z0) in enumerate(zip(g,g0))],best=[[text(t) for t in z] for z in best_for(n,ty)]))
    return dict(babies=r,skill=list(s[1:]),skill_known=known,activity=list(activity(num(x['activity']),num(y['activity']))[1:]))

# ---------- the best plan for every fusion chance ----------
def _best():
    out={}
    for r in csv.DictReader(open(os.path.join(HERE,'best_traits.csv'),encoding='utf-8-sig')):
        f=lambda s:[(m[0],m[1]) if (m:=x.strip().rsplit(' ',1))[-1].isdigit() else (x.strip(),'') for x in s.split(' / ')]
        out[r['deviant']]=tuple(f(r[c]) if r[c] else [] for c in('general','type','deviated')); VBEST[r['deviant']]=set((r.get('variants') or '').split(' / '))-{''}
    return out
VBEST={}; BEST=_best(); GOOD_={k for o in BEST.values() for z in o for k in z}|{(w,None) for o in BEST.values() for z in o for w,_ in z}     # every trait that is best on some deviant
PART=(25,25,20); RATE=(0,0,.1,.3,.6,1)
def best_for(sp,ty): return BEST.get(sp) or BEST.get(base(sp)) or BEST.get(f'({ty})') or BEST['(Territory)']
GREEN={'Cheer Up'}                                               # the only green trait in the lists; all the others are yellow in the game
def top_for(sp,ty):
    """Best in slot, one list per slot: a yellow trait always goes before a green one, so a green one is only the best where it is all there is (the player, 2027-01-01)"""
    return tuple([k for k in z if k[0] not in GREEN] or z for z in best_for(sp,ty))
SAVED={('Power Rewind','2')}; PLENTY=10                          # every combat deviant wants it and nothing else has any use for it (the player, 2027-01-01)
def uses(sp,ty,asked=()):
    """Whether a saved trait is any good on this deviant, or was asked for by name"""
    return any(tuple(k) in SAVED for k in best_for(sp,ty)[0]) or any(n in asked for n,_ in SAVED)
def reserve(deviants,grade,sp,ty,asked=()):
    """Deviants with a trait that is saved for combat deviants count as too good to use up for any other species: never fodder, and only a second
    parent when nothing else is left. Above PLENTY of them the lowest ones are free. -> the grades to plan with, the slots that are held"""
    if uses(sp,ty,asked): return grade,set()
    c=sorted((d for d in deviants if not d.get('keep') and can_fodder(d) and any(key(t) in SAVED for t in d['traits'])),key=lambda d:(num(d['fusion'])>0,grade.get(d['slot'],0),num(d['skill'])+num(d['activity'])),reverse=True)[:PLENTY]
    h={d['slot'] for d in c}; return {**grade,**{i:max(6,grade.get(i,0)) for i in h}},h
def extra(deviants,grade,names=()):
    """Clean deviants below rank A that still have a fusion chance, the weakest first. Plans may use them as fodder, but only when boosts() says so."""
    return sorted((d for d in deviants if num(d['fusion'])>0 and can_fodder(d) and not d['traits'] and not d.get('keep') and not d.get('linked') and grade.get(d['slot'],0)<3 and base(d['species']) not in names),key=lambda d:(grade.get(d['slot'],0),num(d['skill'])+num(d['activity']),d['slot']))
def boosts(a,b,fo,sp,ty,asked=()):
    """Whether clean fodder raises the chance of a trait worth it: one that is alone in its slot and best in slot for this deviant or asked for by
    name. Cheer Up 3 counts on every deviant that has it in its list, also next to a yellow one (the player, 2027-01-01)."""
    for i in range(3):
        z=[k for d in(a,b,*fo) for k in gives(d,i,ty,sp)]
        if len(z)==1 and (z[0][0] in asked or own_best(sp,z[0][0]) or any(z[0][0].partition(' – ')[0]==w and (not l or z[0][1]==l) for w,l in best_for(sp,ty)[i])): return True
    return False
def own_best(sp,n):
    """The trait of a variant that the guide calls the best choice of its species, like Daydreaming – Moonlit Jewels"""
    return ' – ' in n and n.rpartition(' – ')[2] in VBEST.get(base(sp),())
def never(sp,ty,i,k,strict=False):
    """A trait from the best-in-slot lists that is not listed for this deviant (the player, 2027-01-01). A combat trait never goes on the wrong
    combat deviant: Psychic Kid on a Lonewolf's Whisper. Any other, like Cheer Up 3, is only kept off when best in slot was asked for (strict)."""
    if not k or own_best(sp,k[0]): return False
    n=k[0].partition(' – ')[0]; return (strict or i==1 and ty=='Combat') and (n,None) in GOOD_ and all(n!=w for w,_ in best_for(sp,ty)[i])
def unfit(f,sp,ty,asked=(),strict=False):
    """Fodder that could put such a trait on a baby of this species. asked: what the player asked for by name"""
    return any(k[0] not in asked and never(sp,ty,i,k,strict) for i in range(3) for k in gives(f,i,ty,sp))
@lru_cache(None)
def worth(sp,ty,i,k,bad):
    """0 to 1: how good a trait is in this slot for this deviant; -0.5 for a bad one"""
    if not k: return 0
    if k[0] in bad: return -.5
    if own_best(sp,k[0]): return 1
    if never(sp,ty,i,k): return -.15                             # it would fill a slot that is easier to win while it is empty
    n=k[0].partition(' – ')[0]
    if k in SAVED and not uses(sp,ty): return 0
    for j,(w,l) in enumerate(best_for(sp,ty)[i]):
        if n==w: return max(.6,1-.12*j)*(1 if not l or k[1]==l else .5)
    return .45 if i==0 and k in(('Optimist','5'),('Covert Energy','5'),('Rise and Shine','5')) else .4 if (n,k[1]) in GOOD_ or (n,'') in GOOD_ else .3 if (n,None) in GOOD_ else .2      # best on others: still good when there is nothing better
def listed(sp,ty,i,k):
    if not k: return not best_for(sp,ty)[i]                       # nothing is listed for this slot, so empty is as good as it gets
    return own_best(sp,k[0]) or any(k[0].partition(' – ')[0]==w and (not l or k[1]==l) for w,l in top_for(sp,ty)[i])
def own_score(d,bad):
    """How close a deviant already is to perfect, 0 to 100."""
    f=fact(d); bad=frozenset(bad); g=(f['general'],tuple(k for k,_ in f['typed']),f['deviated'])
    return sum(PART[i]*max([worth(f['sp'],f['type'],i,k,bad) for k in z] or [0]) for i,z in enumerate(g))+15*RATE[min(5,num(d['skill']))]+15*RATE[min(5,num(d['activity']))]

def aims(goal):
    """How deviants are judged: by the best traits for their species, or by one exact target.
    -> wanted traits, trait value, trait is wanted, score of an owned one, rating values, lowest ratings that count"""
    if not goal: return best_for,worth,listed,own_score,RATE,RATE,5,5
    T=[tuple(t) if t else None for t in goal['traits']]; ms,ma=goal['skill'],goal['activity']
    bis=goal.get('kind')=='best' and not goal.get('exact'); A=top_for(goal['species'],goal.get('type')) if bis else ((),)*3      # best in slot: any trait listed for the slot will do
    mine=lambda i,k:bis and bool(k) and bool(T[i]) and listed(goal['species'],goal.get('type'),i,k)
    hit=lambda i,k:bool(k) and (k[0].partition(' – ')[0]==T[i][0] or k[0]==T[i][0] or any(k[0].partition(' – ')[0]==w for w,_ in A[i])) or mine(i,k)
    def bf(sp,ty): return tuple(([t]+[tuple(k) for k in A[i] if tuple(k)!=t]) if t else [] for i,t in enumerate(T))
    def li(sp,ty,i,k): return True if not T[i] else hit(i,k) and (k[0].partition(' – ')[0]==T[i][0] and (not T[i][1] or k[1]==T[i][1]) or k[0]==T[i][0] and (not T[i][1] or k[1]==T[i][1]) or mine(i,k))
    def wo(sp,ty,i,k,bad):
        if not T[i]: return -.5 if k and k[0] in bad else 1          # nothing asked for in this slot
        return 0 if not k else (1 if li(sp,ty,i,k) else .5) if hit(i,k) else -.5 if k[0] in bad else .6 if goal.get('kind')=='best' and any(k[0].partition(' – ')[0]==w and k[1]==l for w,l in best_for(sp,ty)[i] if w in GREEN) else 0
    rs,ra=[tuple(1 if v>=m else .6*v/m for v in range(6)) for m in(ms,ma)]
    def score(d,bad):
        f=fact(d); g=(f['general'],tuple(k for k,_ in f['typed']),f['deviated'])
        return sum(PART[i]*max([wo(f['sp'],f['type'],i,k,bad) for k in z] or [wo(f['sp'],f['type'],i,None,bad)]) for i,z in enumerate(g))+15*rs[min(5,num(d['skill']))]+15*ra[min(5,num(d['activity']))]
    return bf,wo,li,score,rs,ra,ms,ma

def plan(deviants,items,bad,species='',tell=lambda p:None,grade={},goal=None,need=1,no=None,hold=frozenset(),nofod=frozenset(),floor=None,names=()):
    """floor: also tell how likely each step beats this score. hold: only ever the first parent of their own species, and nofod: never fodder (both for group projects)
    no: what the player turned down, for one fusion only: {step number: [slots and items]} in a line, {parent slot: [...]} when everything is paired up"""
    NO={str(k):{str(x) for x in v} for k,v in (no or {}).items()}; off=lambda *k:set().union(*(NO.get(str(x),()) for x in k))
    bf,wo,li,score,rs,ra,ms,ma=aims(goal)
    if goal: species=goal['species']; bad=set(bad)-{t[0] for t in goal['traits'] if t}
    asked={t[0] for t in goal['traits'] if t} if goal and goal.get('kind')=='custom' else set()
    wish={t[0] for t in goal['traits'] if t} if goal else set()
    bad=frozenset(bad); F={d['slot']:fact(d) for d in deviants}; own={d['slot']:score(d,bad) for d in deviants}; val={d['slot']:own_score(d,bad) for d in deviants}
    P=[d for d in deviants if can_parent(d) and not d.get('keep') and (d['slot'] not in hold or F[d['slot']]['sp']==species)]; tgt=[d for d in P if not species or F[d['slot']]['sp']==species]
    if species and not tgt:
        n=sum(F[d['slot']]['sp']==species for d in deviants)
        if any(can_parent(d) and F[d['slot']]['sp']==species for d in deviants): raise ValueError(f'Every {species} with a fusion chance is locked. Unlock one in your list first.')
        raise ValueError(f'Your list has {n} {species}, but none that can be a parent: they have no fusion chance left or are linked. The baby is always one of the two parents\' species, so you need one with a fusion chance first.' if n else f'There is no {species} in your list.')
    if len(P)<2: raise ValueError('You need at least two unlocked deviants with a fusion chance left.')
    if species:
        grade,held=reserve(deviants,grade,species,tgt[0]['type'],wish); Q=[d for d in P if d['slot'] not in held or F[d['slot']]['sp']==species]
        if len(Q)>1: P=Q
    saver={d['slot'] for d in P if any(key(t) in SAVED for t in d['traits'])}; waste=lambda x,y:(x['slot'] in saver or y['slot'] in saver) and not(uses(F[x['slot']]['sp'],x['type']) or uses(F[y['slot']]['sp'],y['type']))
    # a parent stays in storage, so only fodder is used up. Good deviants, kept ones and ones with a chance left are never fodder.
    free=sorted((d for d in deviants if can_fodder(d) and not num(d['fusion']) and not d.get('keep') and val[d['slot']]<45 and grade.get(d['slot'],0)<GUARD and d['slot'] not in nofod),key=lambda d:(grade.get(d['slot'],0),own[d['slot']])); stock={i['id']:[i,item_fact(i),num(i['count'])] for i in items if num(i['count'])>0}
    kind=lambda f:(f['sp'],f['general'],f['typed'],f['deviated'],f['item'])
    weak=[d for d in extra(deviants,grade,{species,*names}) if d['slot'] not in hold and d['slot'] not in nofod] if species else []      # clean ones with a chance, all counted as one kind: '+'
    def weakest(a,b,ban): return [d for d in weak if str(d['slot']) not in ban and d['slot'] not in(a['id'],b['id']) and base(d['species']) not in(a['sp'],b['sp'])]
    def rating(x,y):
        s=skill(num(x['skill']),num(y['skill']))[0]; a=activity(num(x['activity']),num(y['activity'])); return 15*sum(p*w for p,w in zip(s,rs))+15*sum(p*w for p,w in zip(a,ra)),sum(s[ms:])*sum(a[ma:])
    @lru_cache(None)
    def part(pg,fg,clean,sp,ty,i): 
        r=roll(pg,fg,clean); return sum(p*wo(sp,ty,i,k,bad) for k,p in r.items())*PART[i],sum(p for k,p in r.items() if li(sp,ty,i,k))
    def ev(a,b,fod,rt):
        t=perf=0
        for s,p in species_odds(a,b,fod).items():
            if species and s!=species: continue
            ty=a['type'] if s==a['sp'] else b['type']; v=rt[0]; q=rt[1]
            for i in range(3):
                w,l=part(gives(a,i,ty,s)+gives(b,i,ty,s),sum((gives(d,i,ty,s) for d in fod),()),sum(map(bare,fod)),s,ty,i); v+=w; q*=l
            t+=p*v; perf+=p*q
        return t,perf
    def helpers(a,b,avail,room):
        """Kinds of fodder worth trying for this pair: its species, clean ones and carriers of a trait that is good for it."""
        c={}
        for f,n in avail:
            if n<1 or f['sp']=='+': continue
            same=f['sp'] in(a['sp'],b['sp']) and not f['item']; tr=f['general']+tuple(k for k,_ in f['typed'])+f['deviated']
            if any(k[0] in bad for k in tr) or species and unfit(f,species,a['type'] if a['sp']==species else b['type'],wish,bool(goal) and goal.get('kind')=='best'): continue
            v=0
            for sp,ty in {(a['sp'],a['type']),(b['sp'],b['type'])}:
                for i,g in enumerate(gives(f,i,ty,sp) for i in range(3)): v=max([v]+[PART[i]*wo(sp,ty,i,k,bad) for k in g if bf(sp,ty)[i] and li(sp,ty,i,k)])
            if tr and not v: continue
            c[kind(f)]=(v+(3 if same else 0)+(0 if tr else 5),f,n)
        return [(f,n) for _,f,n in sorted(c.values(),key=lambda z:-z[0])[:room]]+[(f,n) for f,_ in avail if f['sp']=='+' and (n:=min(3,len(weakest(a,b,f['ban']))))]
    def best(a,b,rt,avail,room):
        G=helpers(a,b,avail,room); top=(*ev(a,b,(),rt),())
        for m in(1,2,3):
            for ix in itertools.combinations_with_replacement(range(len(G)),m):
                if any(ix.count(i)>G[i][1] for i in set(ix)): continue
                if not careful(a,b,tuple(G[i][0] for i in ix),grade,asked): continue
                if any(G[i][0]['sp']=='+' for i in ix) and not boosts(a,b,tuple(G[i][0] for i in ix),species,a['type'] if a['sp']==species else b['type'],wish): continue
                v,q=ev(a,b,tuple(G[i][0] for i in ix),rt)
                if v-.5*m>top[0]-.5*len(top[2])+1e-6: top=(v,q,tuple(G[i][0] for i in ix))      # each helper has to earn its place
        return top
    def count(ban=()):
        c={}
        for d in free:
            if str(d['slot']) in ban: continue
            k=kind(F[d['slot']]); c[k]=(F[d['slot']],c.get(k,(0,0))[1]+1)
        for i,f,n in stock.values():
            if n>0 and i['id'] not in ban: k=kind(f); c[k]=(f,c.get(k,(0,0))[1]+n)
        return list(c.values())+([(dict(id=0,sp='+',type=None,general=(),typed=(),deviated=(),item=False,ban=ban),3)] if weak else [])
    def take(fo,ban=(),x=None,y=None):
        got=[]
        for f in fo:
            if f['sp']=='+': d=weakest(F[x['slot']],F[y['slot']],ban)[0]; weak.remove(d); got.append(d['slot']); continue
            k=kind(f); d=next((d for d in free if kind(F[d['slot']])==k and str(d['slot']) not in ban),None)
            if d: free.remove(d); got.append(d['slot'])
            else: it=next(s for s in stock.values() if s[2]>0 and kind(s[1])==k and s[0]['id'] not in ban); it[2]-=1; got.append(it[0]['id'])
        return got
    def outcomes(x,y,fo):
        """Every baby of the wanted species this fusion can give: (chance, deviant)"""
        a,b=F[x['slot']],F[y['slot']]; ty=a['type'] if a['sp']==species else b['type']; g=[list(z.items()) for z in slots(a,b,fo,ty,species)]; ps=species_odds(a,b,fo).get(species,0)
        S=skill(num(x['skill']),num(y['skill']))[0]; A=activity(num(x['activity']),num(y['activity']))
        for (k0,p0),(k1,p1),(k2,p2) in itertools.product(*g):
            tr=[dict(name=k[0],level=k[1]) for k in(k0,k1,k2) if k]
            for i in range(1,6):
                for j in range(1,6):
                    if S[i] and A[j]: yield ps*p0*p1*p2*S[i]*A[j],dict(slot=0,species=species,type=ty,skill=str(i),activity=str(j),fusion='1',traits=tr)
    def missing(det,top):
        for n,z in enumerate(bf(top['species'],top['type'])):
            if not z: continue
            nm,l=z[0]
            if not any(o['trait']!='No trait' and li(top['species'],top['type'],n,(o['trait'].rsplit(' ',1)[0],o['trait'][-1]) if o['trait'][-1:].isdigit() else (o['trait'],'')) for o in top['slots'][n]): help_.setdefault(text((nm,l)),set()).add(top['species'])
    def wanted(): src={t:n for n,t in ITEMS}; return [dict(trait=t,source=src.get(t,''),species=sorted(s)) for t,s in sorted(help_.items(),key=lambda z:-len(z[1]))][:8]
    def shop(steps):
        """What one more of each animal, item or mutagen would do for the fusion it helps most."""
        out=[]
        for i in items:
            f=item_fact(i); top=None; n=0
            for no,s in enumerate(steps):
                a,b,rt,fo,v,q=s['_']
                if i['id'] in s['no'] or f in fo or not any(i['trait']==w for d in(a,b) if not species or d['sp']==species for z in bf(d['sp'],d['type']) for w,_ in z): continue   # already used here, or not a best trait
                w=max((ev(a,b,c,rt) for c in ([fo+(f,)] if len(fo)<3 else [fo[:j]+fo[j+1:]+(f,) for j in range(3)]) if careful(a,b,c,grade,asked)),key=lambda z:z[0],default=None)
                if not w: continue                               # it would be a gamble here
                g=w[0]-v
                if g>1: n+=1
                g2=w[0]**2-v*abs(v)                              # a gain on a strong fusion counts for more
                if g>1 and (top is None or g2>top[0]): top=(g2,no+1,v,w[0],q,w[1])
            if top: out.append(dict(id=i['id'],gain=top[0],helps=n,step=top[1],before=top[2],after=top[3],perfect_before=top[4],perfect_after=top[5]))
        for s in steps: s.pop('_')
        return sorted(out,key=lambda z:-z['gain'])
    def chain():
        """One line of fusions towards the best possible baby of one species; each wanted baby is a parent in the next step."""
        live=list(P); steps=[]; lines=[]
        while len(lines)<40:
            first=len(steps); baby=None; cur=0; total=1
            while len(steps)-first<6:
                ban=off(len(steps)); ok=[d for d in live if str(d['slot']) not in ban]
                pr=[(baby,y) for y in ok if y['slot'] not in hold] if baby else [(x,y) for x,y in itertools.combinations(ok,2) if species in(F[x['slot']]['sp'],F[y['slot']]['sp']) and not(x['slot'] in hold and y['slot'] in hold)]
                av=count(ban); rk=[]; qk={}
                for n,(x,y) in enumerate(pr):
                    a,b=F[x['slot']],F[y['slot']]; k=(kind(a),kind(b))
                    if k not in qk: qk[k]=best(a,b,(0,1),av,5)[2]
                    rk.append((ev(a,b,qk[k],rating(x,y))[0],n))
                top=None; rk.sort(reverse=True)
                for _,n in rk[:14]:
                    x,y=pr[n]; v,q,fo=best(F[x['slot']],F[y['slot']],rating(x,y),av,8); O=[(p,score(d,bad),d) for p,d in outcomes(x,y,fo)]; gain=sum(p*max(0,o-cur) for p,o,_ in O)
                    if top is None or gain>top[0]+1e-9: top=(gain,x,y,fo,O,v,q)
                if not top or top[0]<(1.5 if len(steps)>first else 1e-9): break
                gain,x,y,fo,O,v,q=top; aim=max(O,key=lambda z:z[0]*max(0,z[1]-cur)); sure=sum(p for p,o,_ in O if o>=aim[1]-1e-9); got=take(fo,ban,x,y); live[:]=[d for d in live if d['slot'] not in got]; det=detail(x,y,fo,bad)
                missing(det,next(z for z in det['babies'] if z['species']==species)); total*=sure; n=len(steps)+1; baby={**aim[2],'slot':f'baby{n}'}; by[baby['slot']]=baby; F[baby['slot']]=fact(baby); own[baby['slot']]=cur=aim[1]; val[baby['slot']]=own_score(baby,bad)
                steps.append(dict(a=x['slot'],b=y['slot'],fodder=got,no=sorted(ban),_=(F[x['slot']],F[y['slot']],rating(x,y),fo,v,q),score=v,perfect=q,aim=dict(species=species,skill=baby['skill'],activity=baby['activity'],traits=[text(key(t)) for t in baby['traits']],score=cur),aim_chance=sure,**({} if floor is None else dict(beats=sum(p for p,o,_ in O if o>floor+1))),best=[[text(t) for t in z] for z in bf(species,baby['type'])],**det))
                for d in(x,y):                                       # both parents stay, now without a chance, so a weak one can be fodder later
                    if d in live: live.remove(d)
                    if d in weak: weak.remove(d)
                    if not str(d['slot']).startswith('baby') and val[d['slot']]<45 and not d.get('keep') and grade.get(d['slot'],0)<GUARD and d['slot'] not in nofod: free.append(d)
                tell(min(.99,max(len(steps)/6 if need<=1 else 0,(sum(l['total'] for l in lines)+.01)/need)))
                if cur>=99: break
            if len(steps)==first: break
            full=not goal or cur>=99
            if lines and (not full or not goal and cur<.9*lines[0]['score']): del steps[first:]; break      # what is left cannot make another good one
            lines.append(dict(first=first,n=len(steps)-first,total=total,score=cur,full=full))
            if not full or need<=1 or sum(l['total'] for l in lines)>=need: break
        have=max((own[d['slot']] for d in deviants if F[d['slot']]['sp']==species),default=0)
        return dict(shop=shop(steps),steps=steps,left=[],wanted=wanted(),species=species,chain=True,total=lines[0]['total'] if lines else 0,have=have,lines=lines)
    by={d['slot']:d for d in deviants}; help_={}
    if species: return chain()
    # 1. how good each possible pair is, using typical fodder
    av=count(); quick={}; W={}; ps=[(x,y) for x,y in itertools.combinations(P,2) if not waste(x,y) and (not NO or str(y['slot']) not in off(x['slot']) and str(x['slot']) not in off(y['slot']))]
    for n,(x,y) in enumerate(ps):
        a,b=F[x['slot']],F[y['slot']]; rt=rating(x,y); k=(kind(a),kind(b)); 
        if k not in quick: quick[k]=best(a,b,(0,1),av,6)[2]
        W[x['slot'],y['slot']]=W[y['slot'],x['slot']]=(ev(a,b,quick[k],rt)[0]/100)**2
        if n%200==0: tell(.8*n/len(ps))
    # 2. pair them up: best first, then swap partners while that helps
    M=[]; used=set()
    for (i,j),w in sorted(((k,w) for k,w in W.items() if k[0]<k[1]),key=lambda z:-z[1]):
        if i not in used and j not in used and w>0: M.append([i,j]); used|={i,j}
    w=lambda i,j:W.get((i,j),-1); idle=[d['slot'] for d in P if d['slot'] not in used]
    for _ in range(12):
        moved=False
        for m in range(len(M)):
            for n in range(m+1,len(M)):
                (i,j),(k,l)=M[m],M[n]; now=w(i,j)+w(k,l); o=max(((w(i,k)+w(j,l),[i,k],[j,l]),(w(i,l)+w(j,k),[i,l],[j,k])),key=lambda z:z[0])
                if o[0]>now+1e-9: M[m],M[n]=o[1],o[2]; moved=True
            for q in range(len(idle)):
                i,j=M[m]
                for keepi,out in((i,j),(j,i)):
                    if w(keepi,idle[q])>w(i,j)+1e-9: M[m]=[keepi,idle[q]]; idle[q]=out; moved=True; break
        if not moved: break
    tell(.85); M.sort(key=lambda p:-w(*p)); steps=[]
    # 3. hand out the real fodder and items, best fusions first
    for i,j in M:
        x,y=by[i],by[j]; ban=off(i,j); v,q,fo=best(F[i],F[j],rating(x,y),count(ban),9); det=detail(x,y,fo,bad); top=det['babies'][0]; missing(det,top)
        steps.append(dict(_=(F[i],F[j],rating(x,y),fo,v,q),a=i,b=j,fodder=take(fo,ban),no=sorted(ban),score=v,perfect=q,best=[[text(t) for t in z] for z in bf(top['species'],top['type'])],**det))
    steps.sort(key=lambda s:(-s['perfect'],-s['score'])); inn={z for m in M for z in m}
    return dict(shop=shop(steps),steps=steps,left=[d['slot'] for d in P if d['slot'] not in inn],wanted=wanted(),species='',chain=False)

# ---------- copying a good trait onto a cheap deviant ----------
GOOD=30                                                          # a trait worth this many points is worth copying
def copies(deviants,bad,grade,R,count=10,no=None,first=None):
    """A line of up to `count` fusions that makes as many copies of good traits as it can. A carrier keeps its trait and the baby of a
    low deviant gets it too. Such a baby has a fusion chance of its own, so it can pass the trait on in a later step.
    first: {trait: how many copies to make before anything else}
    no: {"trait#1": [slots turned down for the first copy of that trait]}"""
    bad=set(bad); NO={str(k):{str(x) for x in v} for k,v in (no or {}).items()}; F={d['slot']:fact(d) for d in deviants}; sc={d['slot']:R.score(d,bad) for d in deviants}; own={}; count=max(1,min(200,count))
    lw={d['slot']:max(grade.get(d['slot'],0),min(6,R.species(d['species']))) for d in deviants}; low=lambda d:lw[d['slot']]; rank=lambda d:(low(d),sc[d['slot']])
    def traits(d): f=F[d['slot']]; return [(0,k) for k in f['general']]+[(1,k) for k,_ in f['typed']]+[(2,k) for k in f['deviated']]
    for d in deviants:
        for i,k in traits(d):
            if k[0] not in bad and R.rated(k[0]) and R.points(k[0],k[1] or None)>=GOOD: own.setdefault((i,k),[]).append(d)
    good={d['slot'] for L in own.values() for d in L}; isbad={d['slot']:any(t['name'] in bad for t in d['traits']) for d in deviants}
    P=sorted((d for d in deviants if can_parent(d) and not d.get('keep')),key=rank); cheap=lambda d:low(d)<3 and d['slot'] not in good and not isbad[d['slot']] and not d.get('keep') and can_fodder(d)
    pool=[d for d in deviants if cheap(d) and not num(d['fusion'])]; spares=[d for d in extra(deviants,grade) if cheap(d)]; busy=set(); gone=set(); steps=[]; stuck=[]; T={}; blank=lambda f,i,ty:not([x for x,z in f['typed'] if z==ty] if i==1 else f[('general','typed','deviated')[i]])
    kinds={(base(d['species']),d['type']) for d in deviants if d['type']}; use={}
    for sp,ty in kinds:
        for t in {tuple(t) for o in best_for(sp,ty) for t in o}: use[t]=use.get(t,0)+1/len(kinds)
    # how much one more copy is wanted: a high rating counts most, then how many kinds of deviant use the trait at its best, then how few you have
    want=lambda k,have:R.points(k[0],k[1] or None)**2/100*(1+use.get(tuple(k),0))/(1+have/5)
    for (i,k),L in own.items():
        ch=[d for d in P if any(d is x for x in L)]; T[i,k]=dict(name=text(k),pts=R.points(k[0],k[1] or None),ty=slot_of(k[0]) if i==1 else None,has={d['slot'] for d in L},ch=len(ch),src=[(d,1.0) for d in ch if grade.get(d['slot'],0)<6],want=want(k,len(L)),made=0,exp=0,cand=None,save=bool(ch) and all(grade.get(d['slot'],0)>=6 for d in ch))
    def find(i,k,t):
        """The best next fusion for this trait: (value, chance, parents, fodder)"""
        ban=NO.get(f"{t['name']}#{t['made']+1}",set()); ty=t['ty']; free=lambda d:d['slot'] not in busy and str(d['slot']) not in ban; top=None
        A=sorted(((d,r) for d,r in t['src'] if free(d)),key=lambda z:(-z[1],rank(z[0])))[:5]; B=[d for d in P if free(d) and d['slot'] not in t['has'] and (not ty or d['type']==ty)][:40]
        more=[d for d in spares if d['slot'] not in gone and free(d)] if (k in GOOD_ or (k[0],'') in GOOD_ or any(own_best(base(d['species']),k[0]) for d,_ in A)) and sum(free(d) for d in P)>2*(count-len(steps))+3 else []
        fod=sorted((d for d in pool if d['slot'] not in gone and str(d['slot']) not in ban and blank(F[d['slot']],i,ty)),key=lambda d:(len(d['traits'])>0,*rank(d)))
        for a,r in A:
            for b in B:
                fa,fb=F[a['slot']],F[b['slot']]; sp=F[min((a,b),key=rank)['slot']]['sp']; same=[d for d in fod if F[d['slot']]['sp']==sp and not d['traits']][:3]; rest=[d for d in fod if d not in same]; clean=[d for d in rest if not d['traits']]; wk=[d for d in more if F[d['slot']]['sp'] not in(fa['sp'],fb['sp'])] if sum(len(gives(f,i,ty,sp)) for f in(fa,fb))==1 else []; fo=(same+clean+wk[:3]+[d for d in rest if d['traits']])[:3]; ff=tuple(F[d['slot']] for d in fo); p=0
                for s,q in species_odds(fa,fb,ff).items():
                    z=fa['type'] if s==fa['sp'] else fb['type']
                    if not ty or z==ty: p+=q*slots(fa,fb,ff,z,s)[i].get(k,0)
                v=r*(p-.04*low(b)-.06*low(a)-.3*(b['slot'] in good)-.1*(isbad[a['slot']] or isbad[b['slot']]))
                if p>0 and (top is None or v>top[0]+1e-9): top=(v,p,r,a,b,fo,ff)
        return top
    while len(steps)<count:
        best=None
        for (i,k),t in T.items():
            c=t['cand']
            if c is None or c and (c[3]['slot'] in busy or c[4]['slot'] in busy or any(d['slot'] in gone for d in c[5])): c=t['cand']=find(i,k,t) or ()
            if c: w=t['want']*c[1]*c[2]/(1+t['made'])+(1000 if t['exp']<(first or {}).get(t['name'],0)-1e-9 else 0)                         # good traits that are scarce come first, but every good one gets a turn
            if c and (best is None or w>best[0]+1e-9): best=(w,i,k)
        if not best: break
        _,i,k=best; t=T[i,k]; _,p,r,a,b,fo,ff=t['cand']; det=detail(a,b,ff,bad); n=len(steps)+1; t['made']+=1; t['exp']+=r*p; key_=f"{t['name']}#{t['made']}"; busy|={a['slot'],b['slot']}|{d['slot'] for d in fo if d in spares}; gone|={d['slot'] for d in fo}
        z=max((z for z in det['babies'] if (not t['ty'] or z['type']==t['ty']) and any((q['name'],q['level'])==tuple(k) for q in z['slots'][i])),key=lambda z:z['p']); top=lambda L:str(max(range(5),key=lambda j:L[j])+1)
        baby=dict(slot=f'baby{n}',species=z['species'],type=z['type'],skill=top(det['skill']),activity=top(det['activity']),fusion='1',traits=[dict(name=k[0],level=k[1])]); F[baby['slot']]=fact(baby); sc[baby['slot']]=R.score(baby,bad); lw[baby['slot']]=min(5,R.species(baby['species'])); isbad[baby['slot']]=False
        t['src'].append((baby,r*p)); t['has'].add(baby['slot'])
        for q in T.values(): q['cand']=None if q is t else q['cand']
        for d in(a,b):                                               # a poor parent has done its job, so it can be fodder in a later step
            if not str(d['slot']).startswith('baby') and num(d['fusion'])==1 and cheap(d): pool.append(d)
        steps.append(dict(a=a['slot'],b=b['slot'],fodder=[d['slot'] for d in fo],no=sorted(NO.get(key_,())),key=key_,aim=dict(species=z['species'],skill=baby['skill'],activity=baby['activity'],traits=[t['name']],copy=t['name']),copy=dict(trait=t['name'],p=p,total=r*p,nth=t['made'],points=t['pts'],want=t['want'],have=len(own[i,k]),chance=t['ch'],dear=not str(a['slot']).startswith('baby') and low(a)>=GUARD),**det))
    for s in steps:                                              # copying is about the trait, so any deviant may carry it (the player, 2027-01-01)
        for o in(o for b in s['babies'] for z in b['slots'] for o in z): o['fit']='' if o['fit']=='never' else o['fit']
    for t in T.values():
        if not t['made']: stuck.append(dict(trait=t['name'],chance=t['ch'],no=len(NO.get(t['name']+'#1',())),save=t['save'],later=bool(t['cand'])))
    return dict(steps=steps,stuck=stuck,copy=True,asked=count,average=sum(s['copy']['total'] for s in steps),made=[dict(trait=t['name'],n=t['made']) for t in sorted(T.values(),key=lambda t:-t['pts']) if t['made']],chain=False,shop=[],wanted=[],left=[],species='')
