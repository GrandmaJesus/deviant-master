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

def bar_profile(f):
    """Brightness of the scrollbar line against its surroundings, one value per screen row of the track."""
    s=f[VIEW_TOP:VIEW_BOT,BAR_X-10:BAR_X+12].astype(np.float32).mean(2)
    return (s[:,9:11].mean(1)-(s[:,2:5].mean(1)+s[:,16:19].mean(1))/2).astype(np.float32)

def scroll_rows(profile,top_y,total):
    """Absolute scroll in pixels, from the thumb position plus the exact grid phase of the outlined slot."""
    view=VIEW_BOT-VIEW_TOP; rows=-(-total//COLS); content=rows*PITCH-(PITCH-CELL)
    if content<=view: return 0,1.0
    L=view*view/content; maxs=content-view+PITCH; phase=(GY-top_y)%PITCH; c=np.concatenate([[0],np.cumsum(profile)]); out=[]
    if phase>PITCH-4: phase-=PITCH
    for s in range(phase,int(maxs)+1,PITCH):
        a=int(round(max(0,s)*(view-L)/(content-view))); a=min(a,int(view-L)); b=int(a+L); e=int(min(40,L/2))
        ins=(c[b]-c[a])/(b-a); up=(c[a]-c[max(0,a-e)])/max(1,a-max(0,a-e)); dn=(c[min(view,b+e)]-c[b])/max(1,min(view,b+e)-b)
        out.append((min(ins-up if a>8 else 99,ins-dn if b<view-8 else 99),s))
    out.sort(reverse=True); margin=out[0][0]-out[1][0] if len(out)>1 else 99
    return max(0,out[0][1]),float(margin)
