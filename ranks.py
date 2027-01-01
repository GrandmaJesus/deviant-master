"""How hard to get and how useful everything is, from D to SSS. The starting ranks in ranks.csv are guesses; the player's own choices win."""
import csv, os
import fusion as F
SCALE=['D','C','B','A','S','SS','SSS','X']; X=7              # X is not a step on the scale: it marks what can never be fused
def rows(): return list(csv.DictReader(open(os.path.join(F.HERE,'ranks.csv'),encoding='utf-8-sig')))
START={r['key']:SCALE.index(r['rank']) for r in rows()}
LEVELS={r['trait']:int(r['highest_level_known']) for r in F.ROWS if r['highest_level_known']}
KEEP=3                                                           # only from A up is anything worth a warning
GAP=2                                                            # warn when something used is this many ranks above the baby
STEPS=(0,15,30,45,60,75,90)                                     # a score of 0 to 100 becomes a rank: D from 0, C from 15 ... SSS from 90
def of(p): return sum(p>=x for x in STEPS)-1
def tnum(v): return int(v) if v not in(None,'') else None
POINTS={r['trait']:r for r in csv.DictReader(open(os.path.join(F.HERE,'trait_points.csv'),encoding='utf-8-sig'))}
SOURCE={t:n for n,t in F.ITEMS}                                  # the animal or item a deviated trait comes from
BYRANK=(10,25,40,55,70,82,95)                                    # a deviated trait is worth as much as its source is ranked
# The most each part can give. A perfect S species adds up to FULL, which counts as 100.
SPECIES=(0,8,15,22,30,33,36); RATING=(0,0,2,4.5,7.5,11); SLOTS=(10,13,11); CHANCE=10; FULL=96; BADSHARE=.2; AWAKE=-60
class Ranks:
    def __init__(s,own=None,pts=None):
        s.pts={k:v for k,v in (pts or {}).items() if isinstance(v,(int,float))}
        own={k:'D' if v in('E','F') else v for k,v in (own or {}).items()}; s.own={k:SCALE.index(v) for k,v in own.items() if v in SCALE and (v!='X' or k[:2]=='s|')}      # E and F were ranks once
    def get(s,k): return s.own.get(k,START.get(k))
    def species(s,n):
        """Every version of a species has the rank of the species."""
        r=s.get('s|'+F.base(n)); return 3 if r is None else r
    def points(s,n,l=None,typ=None):
        """What a trait is worth, up to 100. Bad ones are below 0. Without a level: its highest level."""
        b,_,v=n.partition(' – '); own=s.pts.get(n); src=SOURCE.get(n)
        if own is not None: p=own
        elif src and n not in POINTS and F.slot_of(n)=='deviated': r=s.get('i|'+src); p=BYRANK[min(6,r or 0)]
        else:
            r=POINTS.get(n) or POINTS.get(v)
            if r: p=tnum(r['combat'] if typ=='Combat' else r['other'] if typ else None); p=tnum(r['points']) if p is None else p
            elif v and b in POINTS: p=min(90,tnum(POINTS[b]['points'])+6)         # a special version of a known trait is a little better
            else: p=45 if v or any(q['trait']==n and q['category'].startswith('Variant') for q in F.ROWS) else 10
        k=n if n in LEVELS else None
        if l is None or not k: return p
        m=LEVELS[k]; x=int(l) if str(l).isdigit() else 1
        return round(p*(x+1)/(m+1)) if p<0 else round(p*(.35+.65*(x-1)/max(1,m-1))) if x<m else p
    def rated(s,n):
        """Whether this is a real trait with a rating, and not a special version of a species."""
        b,_,v=n.partition(' – '); return n in s.pts or any(x in POINTS for x in(n,v,b)) or n in SOURCE
    def trait(s,n,l=None): return of(max(0,s.points(n,l)))
    def dormant(s,n): b,_,v=n.partition(' – '); return any((POINTS.get(x) or {}).get('dormant') for x in(n,v,b))
    def card(s,n):
        """The numbers of a trait for the Ranks page: its highest level, every level, and per type where that differs."""
        p=s.points(n); m=LEVELS.get(n); c={t:s.points(n,None,t) for t in('Combat','Territory')}
        return dict(p=p,levels=[s.points(n,str(i)) for i in range(1,m+1)] if m else [],types=c if len(set(c.values()))>1 else {},source=SOURCE.get(n,'') if F.slot_of(n)=='deviated' else '')
    def item(s,i):
        r=s.get('i|'+i['name'])
        return r if r is not None else 6 if i['kind']=='mutagen' else 0
    def best(s,sp,typ,i):
        """The most a trait in this slot can sensibly be worth on this species."""
        p=max([s.points(w,l or None,typ) for w,l in F.best_for(sp,typ)[i]] or [40]); return max(1,min(p,70) if i==2 else p)
    def part(s,sp,typ,i,k,bad,sleeps=False,copy=False):
        """What one trait adds to the score of a deviant of this species."""
        n,l=k; p=s.points(n,l or None,typ)
        if n in bad: return BADSHARE*(p if p<0 else -25)
        if not copy and F.never(sp,typ,i,k): return 0                          # good, but not on this deviant
        if sleeps and n.partition(' – ')[0]=='Rise and Shine': return BADSHARE*AWAKE       # it keeps awake what should be dormant
        return SLOTS[i]*min(1,max(0,p)/s.best(sp,typ,i))
    def score(s,d,bad,why=False):
        """0 to 100: species, both ratings, the best trait of each slot and a fusion chance, less every bad trait."""
        sp,typ=F.base(d['species']),d['type'] if d['type'] in F.TYPES else 'Territory'; sleeps=any(s.dormant(t['name']) for t in d['traits']); good=[0,0,0]; minus=0
        for t in d['traits']:
            z=F.slot_of(t['name']); i=0 if z=='general' else 2 if z=='deviated' else 1; v=s.part(sp,typ,i,(t['name'],t['level']),bad,sleeps)
            if v<0: minus+=v
            else: good[i]=max(good[i],v)
        P=[('species',SPECIES[min(6,s.species(d['species']))]),('ratings',RATING[min(5,F.num(d['skill']))]+RATING[min(5,F.num(d['activity']))]),('good traits',sum(good)),('fusion chance',CHANCE if F.num(d['fusion'])>0 and not d.get('linked') else 0),('bad traits',minus)]
        t=max(0,min(100,round(sum(v for _,v in P)*100/FULL))); return (t,[[n,round(v*100/FULL)] for n,v in P]) if why else t
    def deviant(s,d,bad): return X if not F.can_fodder(d) or s.species(d['species'])==X else of(s.score(d,bad))
    def baby(s,det,bad):
        """Rank of the average baby of a fusion."""
        r=sum(p*RATING[i+1] for k in('skill','activity') for i,p in enumerate(det[k]))+CHANCE; t=0
        for b in det['babies']:
            ty=dict(F.SPECIES).get(b['species'],'Territory'); sl=sum(o['p'] for z in b['slots'] for o in z if o['name'] and s.dormant(o['name'])); v=SPECIES[min(6,s.species(b['species']))]+r
            for i,z in enumerate(b['slots']):
                for o in z:
                    if o['name']: k=(o['name'],o['level']); v+=o['p']*((1-min(1,sl))*s.part(b['species'],ty,i,k,bad,False,'copy' in det)+min(1,sl)*s.part(b['species'],ty,i,k,bad,True,'copy' in det))
            t+=b['p']*max(0,v)
        return of(min(100,round(t*100/FULL)))
    def trade(s,step,by,items,bad):
        """Adds the baby's rank and what is worth more than the baby. A parent stays, but its fusion chance is gone."""
        g=s.baby(step,bad); step['baby_rank']=SCALE[g]; step['costly']=[]
        for k in [step['a'],step['b'],*step['fodder']]:
            r=s.deviant(by[k],bad) if k in by else s.item(items[k]) if k in items else None
            if r is not None and r>=KEEP and r-g>=GAP: step['costly'].append(dict(id=k,rank=SCALE[r]))
def use(d):
    if d.get('keep'): return 'Locked'
    return 'Parent' if F.can_parent(d) else 'Cannot be fused' if not F.can_fodder(d) else 'Fodder'
