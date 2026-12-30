"""What things were bought for and seen for. A range shows from the first price, a price to look for once there are enough."""
import time, uuid
ENOUGH=5; RECENT=60*86400
def clean(p):
    import share
    if not isinstance(p,dict): return None
    try: v=float(p.get('price')); n=int(p.get('count') or 1)
    except (TypeError,ValueError,OverflowError): return None
    if not 0<v<1e10 or not share.s(p.get('name')): return None
    return dict(id=share.s(p.get('id'),40) or uuid.uuid4().hex,name=share.s(p.get('name')),how='bought' if p.get('how')=='bought' else 'seen',price=round(v,2),count=max(1,min(9999,n)),when=share.s(p.get('when'),20))
def tidy(v): return round(v) if v>=100 else round(v,2)
def quartile(v):
    v=sorted(v); k=(len(v)-1)/4; i=int(k); return v[i]+(v[min(i+1,len(v)-1)]-v[i])*(k-i)
def summary(P,now=None):
    """P: everyone's prices. The price to look for is the lowest quarter mark, from the last 60 days when those are enough."""
    since=time.strftime('%Y-%m-%d',time.localtime((now or time.time())-RECENT)); out={}
    for p in P: out.setdefault(p['name'],[]).append(p)
    r={}
    for n,L in out.items():
        L.sort(key=lambda p:p['when'],reverse=True); new=[p for p in L if p['when'][:10]>=since]; U=new if len(new)>=ENOUGH else L; v=[p['price'] for p in U]
        r[n]=dict(n=len(L),low=min(v),high=max(v),average=tidy(sum(v)/len(v)),paid=tidy(sum(p['price']*p['count'] for p in B)/sum(p['count'] for p in B)) if (B:=[p for p in U if p['how']=='bought']) else None,good=tidy(quartile(v)) if len(v)>=ENOUGH else None,need=max(0,ENOUGH-len(v)),recent=U is new,list=L[:200])
    return r
