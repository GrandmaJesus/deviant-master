"""Puts real fusion results into trusted.json, which ships with the program and backs up the suggested chances. Only for the maker.
python trust.py [export.json ...]   adds GrandmaJesus's own history, the friends ticked as trusted in the program, and any files named here
python trust.py --drop CODE         takes everything from one person out again (the code is shown when they are added)
Names are never written down: friends show as "Trusted player"."""
import hashlib, json, os, sys
import share, fusion
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,'trusted.json'); DATA=os.environ.get('DEVIANT_DATA') or os.path.join(os.path.expanduser('~'),'Deviant Master','data')
def get(p,other):
    try: return json.load(open(p,encoding='utf-8-sig'))
    except FileNotFoundError: return other
def good(L):
    """Usable fusions only: the baby has to be one of its parents' species."""
    for e in L:
        c=share.entry(e)
        if c and fusion.base(c['baby']['species']) in {fusion.base(c[k]['species']) for k in 'ab'}: yield {**c,'when':c['when'][:10]}
def code(uid): return hashlib.sha256(uid.encode()).hexdigest()[:8]
def main(a):
    old=get(OUT,[]); S=get(os.path.join(DATA,'settings.json'),{}); own=list(good(get(os.path.join(DATA,'history.json'),[]))); had=sum(e['by']=='own' for e in old)
    if '--drop' in a: c=a[a.index('--drop')+1]; new=[e for e in old if e['by']!=c]; print('Taken out:',len(old)-len(new))
    else:
        if len(own)<had and '--fewer' not in a: sys.exit(f'Your history has {len(own)} fusions but {had} are in trusted.json. If you deleted some on purpose, add --fewer.')
        new=[{**e,'who':'GrandmaJesus','by':'own'} for e in own]+[e for e in old if e['by']!='own']; ids={e['id'] for e in new}
        for f in [os.path.join(DATA,'friends',u+'.json') for u in S.get('trust',[])]+[x for x in a if x!='--fewer']:
            if not os.path.exists(f): print('Not found:',f); continue
            if f in a: j=share.read(f)
            else: j=get(f,{})
            n=0
            for e in good(j['parts'].get('history',[])):
                if e['id'] not in ids and j['uid']!=S.get('uid'): ids.add(e['id']); new.append({**e,'who':'Trusted player','by':code(j['uid'])}); n+=1
            print(f"{j['name']}: {n} new, code {code(j['uid'])}")
        print('Own:',len(own))
    new.sort(key=lambda e:e['when'],reverse=True)
    with open(OUT,'w',encoding='utf-8',newline='\n') as f: f.write('[\n'+',\n'.join(json.dumps(e,ensure_ascii=False) for e in new)+'\n]\n')
    print('In trusted.json now:',len(new))
if __name__=='__main__': main(sys.argv[1:])
