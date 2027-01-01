"""Find the hover popup, the outlined slot and the scroll position in a 2560x1440 frame. Reads pixels only."""
import cv2, numpy as np, os
HERE=os.path.dirname(os.path.abspath(__file__))
W,H=2560,1440
GX,GY,PITCH,CELL,COLS=1210,437,128,112,6           # storage grid
VIEW_TOP,VIEW_BOT=428,1254                          # visible part of the grid / scrollbar track
BAR_X=1994
LBL=cv2.imread(os.path.join(HERE,'templates','skill_rating.png'),0)
LBLH=cv2.resize(LBL,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA) if LBL is not None else None
LBL_DX=24                                            # label left edge inside the popup

def normalise(f):
    return f if f.shape[:2]==(H,W) else cv2.resize(f,(W,H),interpolation=cv2.INTER_AREA if f.shape[0]>H else cv2.INTER_CUBIC)

def popup(gray):
    """-> (left x, y of 'Skill Rating' label top, score) or None"""
    small=cv2.resize(gray,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
    r=cv2.matchTemplate(small,LBLH,cv2.TM_CCOEFF_NORMED)
    _,s,_,(x,y)=cv2.minMaxLoc(r)
    if s<.6: return None
    x0,y0=max(0,2*x-4),max(0,2*y-4)
    win=gray[y0:y0+LBL.shape[0]+9,x0:x0+LBL.shape[1]+9]
    if win.shape[0]<LBL.shape[0] or win.shape[1]<LBL.shape[1]: return None
    r=cv2.matchTemplate(win,LBL,cv2.TM_CCOEFF_NORMED); _,s,_,(dx,dy)=cv2.minMaxLoc(r)
    contrast=float(np.percentile(gray[y0+dy:y0+dy+LBL.shape[0],x0+dx:x0+dx+LBL.shape[1]],97))
    return (x0+dx-LBL_DX,y0+dy,s,contrast) if s>.75 else None

LINK=cv2.imread(os.path.join(HERE,'templates','linked.png'),0)  # the chain in the top left corner of a linked deviant's square
def links(gray):
    """-> (column, top y) of every square in view that shows the chain. Real ones score .98, the next best thing .53."""
    out=[]
    for c in range(COLS):
        x=GX+c*PITCH; r=cv2.matchTemplate(gray[VIEW_TOP:VIEW_BOT,x:x+38],LINK,cv2.TM_CCOEFF_NORMED).max(1)
        while r.max()>.75: y=int(r.argmax()); out.append((c,y+VIEW_TOP-4)); r[max(0,y-40):y+40]=0
    return out

def linked(f):
    """For a screenshot: is the outlined square linked? None when its top left corner is hidden behind the popup."""
    m=teal(f); h=cv2.erode(m.astype(np.uint8),np.ones((1,60),np.uint8),anchor=(0,0)); v=cv2.erode(m.astype(np.uint8),np.ones((40,1),np.uint8),anchor=(0,0))
    v=cv2.dilate(v,np.ones((5,5),np.uint8)); g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
    for y,x in np.argwhere((h>0)&(v>0))[:50]:
        w=g[max(0,y-4):y+40,max(0,x-4):x+42]
        if w.shape[0]>=LINK.shape[0] and w.shape[1]>=LINK.shape[1]: return bool(cv2.matchTemplate(w,LINK,cv2.TM_CCOEFF_NORMED).max()>.75)
    return None

def teal(f):
    b,g,r=[f[...,i].astype(np.int16) for i in range(3)]
    return (g>150)&(g-r>70)&(b-r>40)&(g>=b)

def slot(f):
    """-> (column, outline top y) of the highlighted slot, or None"""
    m=teal(f[VIEW_TOP-8:VIEW_BOT+8,GX-4:GX+PITCH*COLS+4]); best=None
    for c in range(COLS):
        x=4+c*PITCH
        hor=m[:,x+2:x+CELL-2].sum(1); rows=np.where(hor>40)[0]
        L=m[:,x-3:x+4].any(1); R=m[:,x+CELL-5:x+CELL+4].any(1); side=L|R
        for y in rows:
            below=side[y+3:y+40].mean() if y+40<len(side) else 0
            above=side[max(0,y-40):max(1,y-3)].mean()
            sc=max(below,above)*hor[y]
            if max(below,above)>.6 and (best is None or sc>best[0]+5):
                best=(sc,c,(y if below>=above else y-CELL+2)+VIEW_TOP-8)
    return None if best is None else (best[1],int(best[2]))

def outline(f,p=None):
    """-> (x, y, w, h) of a highlighted square anywhere on screen except in the storage grid, or None. p: the popup, whose colored tag can touch it."""
    m=teal(f[::2,::2]).astype(np.uint8)
    if p: x,y=p[0]//2,p[1]//2; m[max(0,y-64):max(0,y-10),max(0,x-2):x+284]=0
    n,_,st,_=cv2.connectedComponentsWithStats(cv2.dilate(m,np.ones((3,3),np.uint8)),connectivity=8); best=None
    for x,y,w,h,a in st[1:]:
        if not(35<=w<=130 and 20<=h<=130 and h<=1.3*w) or a>.4*w*h: continue
        b=m[y:y+h,x:x+w]; sides=[b[:5].any(0).mean(),b[-5:].any(0).mean(),b[:,:5].any(1).mean(),b[:,-5:].any(1).mean()]
        if sum(v>.75 for v in sides)<3 or min(sides[2:])<.6: continue    # the edge of a list can cut off its top or bottom
        X,Y=2*int(x)+2,2*int(y)+2; c=round((X-GX)/PITCH)
        if 0<=c<COLS and abs(X-GX-c*PITCH)<7 and VIEW_TOP-20<Y<VIEW_BOT and abs(2*w-4-CELL)<12: continue
        if best is None or a>best[0]: best=(a,(X,Y,2*int(w)-4,2*int(h)-4))
    return best and best[1]

SHELF=cv2.imread(os.path.join(HERE,'templates','shelves.png'),0)   # "Listed Items", the heading above a vending machine's list
def shelves(g):
    """Is the list of a vending machine open?"""
    return bool(cv2.matchTemplate(g[342:388,144:304],SHELF,cv2.TM_CCOEFF_NORMED).max()>.7)
def shelf_row(f):
    """-> (x, y, w, h) of the highlighted picture in a vending machine's list, or None. Its right edge is the part that is always colored."""
    on=np.concatenate([[0],teal(f[384:1180:2,224:244:2]).any(1).astype(np.int8),[0]]); a=np.where(np.diff(on)==1)[0]; b=np.where(np.diff(on)==-1)[0]
    if not len(a): return None
    k=int((b-a).argmax()); h=2*int(b[k]-a[k]); return (150,384+2*int(a[k]),86,h) if 40<=h<=110 else None
TITLE,STOCK=(slice(206,248),slice(178,560)),(slice(206,248),slice(690,815))   # its title, and the count of its items (like 15/99)
def place(o,shop):
    """What the highlighted square belongs to: a vending machine, the character's own 8 wide inventory, or another menu"""
    if shop: return 'shop'
    if not o: return 'other'
    c=round((o[0]-136)/PITCH); return 'bag' if 0<=c<8 and abs(o[0]-136-c*PITCH)<9 and abs(o[2]-CELL)<12 else 'other'

def alike(a,b):
    """Do two small pictures of the screen show the same rows in the vending machine's list?"""
    hp=lambda g:(lambda f:f-cv2.GaussianBlur(f,(0,0),4))(g[98:290].astype(np.float32))[:,38:60]; a,b=hp(a),hp(b); n=0
    for i in range(0,182,26):                                     # the pictures of the 7 rows in view
        u,v=a[i:i+26],b[i:i+26]; p,q=(u*u).sum(),(v*v).sum(); n+=max(p,q)<2*u.size or float((u*v).sum()/max(1e-6,np.sqrt(p*q)))>.75
    return n>=5

def chained(g,o):
    """Does the square at o show the chain of a linked deviant?"""
    w=g[max(0,o[1]-4):o[1]+40,max(0,o[0]-4):o[0]+42]
    return bool(w.shape[0]>=LINK.shape[0] and w.shape[1]>=LINK.shape[1] and cv2.matchTemplate(w,LINK,cv2.TM_CCOEFF_NORMED).max()>.75)

def moved(a,b):
    """Two looks at squares in a list of unknown size: is it the same square? a, b: (small picture of the screen, its outline).
    The list may have been scrolled in between, so the squares around both are compared."""
    (A,o),(B,q)=a,b
    if A is None or B is None: return False
    if abs(o[0]-q[0])>12: return False
    bot=lambda r:r[1]+r[3]; dy=(q[1]-o[1]) if abs(o[3]-q[3])<8 else 0 if abs(o[1]-q[1])<8 or abs(bot(o)-bot(q))<8 else None
    if dy is None: return False
    hp=lambda g:(lambda f:f-cv2.GaussianBlur(f,(0,0),4))(g.astype(np.float32)); A,B=hp(A),hp(B); s=A.shape[0]/H; pit=max(o[2],q[2])*1.14*s; W_=np.ones_like(A)
    for r,M in((o,0),(q,0)): x,y,w,h=[v*s for v in r]; W_[int(max(0,y-2)):int(y+h+3),int(max(0,x-2)):int(x+w+3)]=M
    def band(k,d):
        """How alike the row k rows further is when the list has moved by d"""
        y0=int(o[1]*s+k*pit); y1=int(y0+pit); x0=int(max(0,(o[0])*s-2.5*pit)); x1=int(min(A.shape[1],o[0]*s+3.5*pit)); d=int(round(d*s))
        if min(y0,y0+d)<0 or max(y1,y1+d)>A.shape[0]: return -1
        u,v,w=A[y0:y1,x0:x1],B[y0+d:y1+d,x0:x1],W_[y0:y1,x0:x1]*(W_[y0+d:y1+d,x0:x1]); n=np.sqrt((u*u*w).sum()*(v*v*w).sum()); return float((u*v*w).sum()/n) if n>0 else -1
    near=lambda d:max(min(band(0,d+e),max(band(-1,d+e),band(1,d+e))) for e in(-4,0,4))
    still=near(0)
    if abs(dy)<8: return still>.6
    there=near(dy); return there>.6 and there>still+.1

def bar_profile(f):
    """Brightness of the scrollbar line against its surroundings, one value per screen row of the track."""
    s=f[VIEW_TOP:VIEW_BOT,BAR_X-10:BAR_X+12].astype(np.float32).mean(2)
    return (s[:,9:11].mean(1)-(s[:,2:5].mean(1)+s[:,16:19].mean(1))/2).astype(np.float32)

def thumbs(top_y,total):
    """Every scroll that fits the height of the outlined slot, with the rows of the track the scrollbar would cover."""
    view=VIEW_BOT-VIEW_TOP; rows=-(-total//COLS); content=rows*PITCH-(PITCH-CELL)
    if content<=view: return [0],np.zeros((1,view),np.float32)
    L=view*view/content; phase=(GY-top_y)%PITCH; S=[]; M=[]
    if phase>PITCH-4: phase-=PITCH
    for s in range(phase,int(content-view+PITCH)+1,PITCH):
        a=min(int(round(max(0,s)*(view-L)/(content-view))),int(view-L)); m=np.zeros(view,np.float32); m[a:int(a+L)]=1; S.append(s); M.append(m)
    return S,np.array(M)

STEP,STILL,BAR,CAP,KNOWN=1,3,6,40,2                              # weights of: hover order, what moved between two looks, the scrollbar itself, one odd look, the scrollbar against the known background
def track(looks,total,cols=None,extra=None):
    """Scroll of every look at a deviant, worked out together. looks: [(bar profile, outline top y)] in the order they were seen.
    The storage screen is see-through, so a bright background can hide the scrollbar. The background stays put though: between two looks
    only the scrollbar changes, so the difference tells how far was scrolled, and all looks vote on the row they started from.
    cols: the column of every look. Most people hover one square after the other, so the next square (or the same one again) is a little more likely.
    extra: per look, a cost for each row (from what is already known to be there). -> [(scroll, how sure)]"""
    n=len(looks); C=[thumbs(y,total) for _,y in looks]; P=[p for p,_ in looks]; view=VIEW_BOT-VIEW_TOP; E=[]
    if not n: return []
    for i,((S,M),p) in enumerate(zip(C,P)):
        e=[]
        for m in M:
            on=np.where(m>0)[0]
            if not len(on): e.append(0.); continue
            a,b=on[0],on[-1]+1; inside=p[a:b].mean()
            e.append(min(inside-p[max(0,a-40):a].mean() if a>8 else 99,inside-p[b:b+40].mean() if b<view-8 else 99,40))
        e=np.array(e); e=np.minimum(e.max()-e,25)/BAR
        if extra: e=e+np.array([extra[i].get(int(round((looks[i][1]-GY+max(0,s))/PITCH)),0) for s in S])
        E.append(e)
    def move(i):
        d=P[i+1]-P[i]; q=C[i+1][1][None]-C[i][1][:,None]; nn=(q*q).sum(2); dot=(q*d).sum(2)
        k=np.clip(dot/np.maximum(nn,1),18,70); left=((d*d).sum()-2*k*dot+k*k*nn)/view; c=np.minimum((left-left.min())/STILL,CAP)
        if cols:
            a,b=[np.array([int(round((looks[j][1]-GY+max(0,s))/PITCH)) for s in C[j][0]])*COLS+cols[j] for j in(i,i+1)]; g=b[None]-a[:,None]; c=c+np.where((g==0)|(g==1),0,STEP)
        return c
    T=[move(i) for i in range(n-1)]
    def solve(E):
        f=[E[0]]; b=[np.zeros(len(E[-1]))]; out=[]
        for i in range(n-1): f.append((f[-1][:,None]+T[i]).min(0)+E[i+1])
        for i in range(n-2,-1,-1): b.append((T[i]+E[i+1][None]+b[-1][None]).min(1))
        for x,y in zip(f,b[::-1]): c=x+y; o=np.argsort(c); out.append((int(o[0]),float(c[o[1]]-c[o[0]]) if len(o)>1 else 99.))
        return out
    out=solve(E); A=np.stack(P)
    for _ in range(3):                                            # now the background is known from the looks where the scrollbar was elsewhere
        on=np.stack([M[k] for (_,M),(k,_) in zip(C,out)])>0; off=~on; both=(on.sum(0)>2)&(off.sum(0)>2)
        if both.mean()<.6: break                                  # too little scrolling to tell the two apart
        back=np.nanmedian(np.where(off|~both,A,np.nan),0); bar=np.nanmedian(np.where(on|~both,A,np.nan),0); X=[]
        for i,((S,M),p) in enumerate(zip(C,P)):
            e=np.abs(p-np.where(M>0,bar,back))[:,both].mean(1); e=np.minimum((e-e.min())*KNOWN,CAP)
            X.append(e+(np.array([extra[i].get(int(round((looks[i][1]-GY+max(0,s))/PITCH)),0) for s in S]) if extra else 0))
        new=solve(X); same=[k for k,_ in new]==[k for k,_ in out]; out=new
        if same: break
    return [(max(0,C[i][0][k]),sure) for i,(k,sure) in enumerate(out)]
