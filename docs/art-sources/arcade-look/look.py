"""The approved arcade look (2026-12-25): draws every perk head on every body.

    .venv/bin/python docs/art-sources/arcade-look/look.py FOLDER

writes approved-offense.png and approved-defense.png there (about 45 seconds). This is the
reference for the game's art: a working sketch, not game code, and nothing imports it.
C is the output pixels per body cell; blur and line widths are tuned for C=5.
The team color (TEAM) and pants (PANTS) are baked in here; the game must keep them tintable.
"""
import math,os,sys
os.environ.setdefault("SDL_VIDEODRIVER","dummy")
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import pygame
pygame.init()
import uniforms as P
G=15  # source picture pixels per art pixel of a head

class Perk(str):
  value=property(str)
# the skin tone of each head, for its neck and arms
HEAD_SKIN={'bulldozer':(162, 90, 54),'sky_high':(234, 150, 102),'broken_record':(210, 126, 78),'wild_card':(238, 222, 206),'spark_plug':(246, 198, 138),'moneybags':(234, 174, 114),'clock_killer':(162, 90, 54),'clutch':(234, 150, 78),'iron_man':(198, 114, 66),'home_run':(174, 90, 54),'brick_wall':(240, 150, 128),'no_fly':(126, 66, 42),'stubborn':(222, 138, 78),'shapeshifter':(246, 162, 114),'pickpocket':(246, 222, 186),'bounty_hunter':(224, 134, 92),'closer':(150, 78, 42),'last_stand':(210, 138, 102),'bruiser':(234, 162, 102),'ball_hawk':(222, 150, 78)}
EAR={"broken_record":765,"wild_card":720,"clock_killer":715,"bulldozer":770,"last_stand":740,"no_fly":700,"spark_plug":720,"home_run":720}
JAW={
"sky_high":[(385,790),(430,835),(500,875),(560,892),(700,892)],
"broken_record":[(395,790),(440,850),(510,885),(560,892),(700,892)],
"wild_card":[(405,780),(470,850),(540,892),(600,908),(700,908)],
"spark_plug":[(390,790),(430,830),(500,870),(560,903),(700,903)],
"moneybags":[(400,790),(440,835),(500,870),(570,890),(700,890)],
"clock_killer":[(380,780),(400,830),(450,870),(520,905),(600,915),(720,915)],
"clutch":[(395,780),(430,840),(490,885),(560,897),(700,897)],
"iron_man":[(390,790),(430,840),(480,880),(560,895),(740,895)],
"home_run":[(395,790),(430,830),(500,880),(570,903),(650,913),(700,913)],
"bulldozer":[(345,860),(400,935),(465,965),(540,976),(840,976)],
"brick_wall":[(365,850),(430,895),(500,928),(740,928)],
"no_fly":[(405,730),(440,780),(520,822),(600,838),(700,838)],
"stubborn":[(380,820),(420,870),(480,900),(560,908),(700,908)],
"shapeshifter":[(400,790),(430,830),(490,870),(540,890),(700,890)],
"pickpocket":[(405,750),(440,810),(500,850),(560,890),(620,920),(690,945)],
"bounty_hunter":[(395,780),(430,830),(500,880),(560,897),(700,897)],
"closer":[(395,790),(430,830),(500,880),(560,903),(700,903)],
"last_stand":[(395,770),(430,840),(490,885),(505,976),(840,976)],
"bruiser":[(385,790),(430,845),(500,885),(560,897),(700,897)],
"ball_hawk":[(400,770),(430,830),(500,870),(560,903),(700,903)]}
def jaw_y(n,x):
  L=JAW[n]
  for (a,b),(c,d) in zip(L,L[1:]):
    if a<=x<=c: return b+(d-b)*(x-a)/(c-a)
  return L[-1][1] if x>L[-1][0] else None
TEAM=(85,20,200); PANTS=(200,200,200)
P.collar_reach=lambda x,y:9
_b={}
def body(k,p):
  if k not in _b: _b[k]=P.process_body(k)
  def comp(ls):
    s=pygame.Surface((560,540),pygame.SRCALPHA)
    for l,c in zip(ls,(None,TEAM,PANTS,HEAD_SKIN[p])):
      l=l.copy()
      if c: l.fill((*c,255),special_flags=pygame.BLEND_RGBA_MULT)
      s.blit(l,(0,0))
    o=pygame.Surface((100,100),pygame.SRCALPHA)
    for r in range(100):
      for c in range(100):
        m=P.cell_rect(c,r).center
        if s.get_rect().collidepoint(m): 
          v=s.get_at(m)
          if v[3]>127: o.set_at((c,r),(*v[:3],255))
    return o
  l,f=_b[k]; return comp(l),comp(f) if f else None
def shade(c,k): return tuple(max(0,min(255,int(v*k))) for v in c)
# -- smooth shapes and shading --
C=5                       # output pixels per body cell (game sprites are 500 wide, so the same size)
TOP=14
Z=.95
NAPE={"sky_high":(312,715),"broken_record":(325,800),"wild_card":(362,800),"spark_plug":(348,745),"moneybags":(328,700),"clock_killer":(312,715),"clutch":(335,800),"iron_man":(322,740),"home_run":(320,740),"bulldozer":(292,720),"brick_wall":(290,700),"no_fly":(330,700),"stubborn":(312,690),"shapeshifter":(320,850),"pickpocket":(345,800),"bounty_hunter":(320,860),"closer":(318,690),"last_stand":(270,810),"bruiser":(318,690),"ball_hawk":(340,800)}
CHIN={"bulldozer":885,"last_stand":850,"no_fly":838,"brick_wall":920,"wild_card":905,"pickpocket":905}
def near(a,b): return abs(a[0]-b[0])+abs(a[1]-b[1])+abs(a[2]-b[2])<54
def up2(w,h,d):
  """Scale2x that also joins colours that are only alike"""
  o={}
  for y in range(h):
    for x in range(w):
      p=d.get((x,y))
      if p is None: continue
      a=d.get((x,y-1),p);b=d.get((x+1,y),p);c=d.get((x-1,y),p);e=d.get((x,y+1),p)
      ab,ac,eb,ec=near(a,b),near(a,c),near(e,b),near(e,c)
      o[2*x,2*y]=a if ac and not ec and not ab else p
      o[2*x+1,2*y]=b if ab and not ac and not eb else p
      o[2*x,2*y+1]=c if ec and not eb and not ac else p
      o[2*x+1,2*y+1]=e if eb and not ab and not ec else p
  return 2*w,2*h,o
def smooth_alpha(mask,r,lo=.38,hi=.62):
  """soft mask surface(gray) -> rounded outline"""
  b=pygame.transform.gaussian_blur(mask,r); raw=bytearray(pygame.image.tobytes(b,"RGB")[::3])
  T=bytes(max(0,min(255,int(255*((v/255-lo)/(hi-lo))))) for v in range(256))
  return raw.translate(T)
_bc={}
def body_hi(k,p,front=False):
  """the cell body re-drawn with smooth region borders and round shading"""
  B,F=body(k,p); src=F if front else B
  if src is None: return None
  cls={}; W0,H0=100,100+TOP
  for y in range(100):
    for x in range(100):
      v=src.get_at((x,y))
      if v[3]:
        q=(0,) if sum(v[:3])<135 or (v[0]<70 and v[2]<60 and v[1]<70) else tuple(c//26 for c in v[:3]); cls.setdefault(q,[]).append((x,y+TOP,v[:3]))
  W,H=W0*C,H0*C; best=[0]*(W*H); col=[None]*(W*H)
  empty=pygame.Surface((W0,H0)); empty.fill((255,255,255)); layers=[]
  for q,v in cls.items():
    s=pygame.Surface((W0,H0)); c=tuple(sum(t[i] for t in v)//len(v) for i in(2,)) if 0 else tuple(sum(t[2][i] for t in v)//len(v) for i in range(3))
    for x,y,_ in v: s.set_at((x,y),(255,255,255)); empty.set_at((x,y),(0,0,0))
    layers.append((s,c))
  layers.append((empty,None))
  for s,c in layers:
    b=pygame.transform.gaussian_blur(pygame.transform.scale(s,(W,H)),3); raw=pygame.image.tobytes(b,"RGB")[::3]
    f=1.0
    if c and sum(c)<135: f=1.06
    for i,v in enumerate(raw):
      if v:
        v*=f
        if v>best[i]: best[i]=v; col[i]=c
  # rounded shading: a height map of every part between dark lines
  hm=pygame.Surface((W,H)); o=pygame.Surface((W,H),pygame.SRCALPHA)
  for i,c in enumerate(col):
    if c:
      o.set_at((i%W,i//W),(*c,255))
      if sum(c)>150: hm.set_at((i%W,i//W),(255,255,255))
  hb=pygame.image.tobytes(pygame.transform.gaussian_blur(hm,9),"RGB")[::3]
  # soften steps between two shades of one colour
  soft=pygame.Surface((W,H)); soft.fill((34,24,43)); soft.blit(o,(0,0)); soft=pygame.transform.gaussian_blur(soft,3)
  for y in range(2,H-2):
    for x in range(2,W-2):
      i=y*W+x; c=col[i]
      if not c: continue
      if y>(TOP+84)*C and c[1]>c[0]*1.15 and c[1]>c[2]*1.15: continue   # grass
      if sum(c)<150: continue
      gx=hb[i+2]-hb[i-2]; gy=hb[i+2*W]-hb[i-2*W]
      l=1+max(-.30,min(.20,(gx*.55+gy*1.0)*.0070))+ (hb[i]-190)*.0006
      sc=soft.get_at((x,y)); mix=.45
      o.set_at((x,y),(*(max(0,min(255,int((c[j]*(1-mix)+sc[j]*mix)*l))) for j in range(3)),255))
  # antialiased silhouette
  m=pygame.Surface((W,H))
  for i,c in enumerate(col):
    if c: m.set_at((i%W,i//W),(255,255,255))
  al=smooth_alpha(m,2,.15,.85)
  q=pygame.Surface((W,H)); q.fill((34,24,43)); q.blit(o,(0,0)); q=pygame.transform.gaussian_blur(q,1)
  r=pygame.Surface((W,H),pygame.SRCALPHA)
  for i,a in enumerate(al):
    if a: r.set_at((i%W,i//W),(*q.get_at((i%W,i//W))[:3],a))
  return r
# -- heads, necks and poses --
N=86; O=4
# body: neck base (cell), torso lean in degrees, extra neck slant, head tilt
POSE={"quarterback":(53,31,0,0,0),"running_back":(52,30,0,0,0),"wide_receiver":(50,31,0,0,0),
"lineman":(61,35,30,.62,7),"defensive_line":(40,34.5,30,.62,7),"linebacker":(48.5,31,10,.22,2),"cornerback":(46.5,31,14,.28,3),"defensive_back":(49,30,4,.08,0)}
ROUND={"brick_wall":(272,520,350,735)}
START={"brick_wall":(322,650),"bulldozer":(305,690),"last_stand":(300,690),"wild_card":(385,700),"no_fly":(350,640),"sky_high":(330,690),"stubborn":(332,640),"closer":(332,640),"bruiser":(332,640)}
S_CURVE={}
def cut_corner(n,x,y):
  if n not in ROUND: return False
  x0,y0,x1,y1=ROUND[n]
  if not y0<y<=y1+20: return False
  t=min(1,(y-y0)/(y1-y0)); return x<x0+(x1-x0)*(1-math.sqrt(1-t*t))**.8
def layers(n):
  src=pygame.image.load(P.SOURCES/f"{n}.png"); h=P.HEADS[n]
  if src.get_size()!=(1024,1024): src=pygame.transform.smoothscale(src,(1024,1024))
  face={}; neck={}; chin=CHIN.get(n,895); ye=chin+60; xe=392+(h.eyes[0]-600)*.5
  xs,ys=S_CURVE.get(n,NAPE[n])
  def lim(y):
    if y<=ys: return -99
    t=min(1,(y-ys)/(ye-ys)); return xs+(xe-xs)*((1-math.cos(t*math.pi))/2 if n in S_CURVE else math.sin(t*math.pi/2))
  infront=lambda x,y:any(P.inside(x,y,s) for s in h.front)
  chain=n in("moneybags","iron_man")
  for gy in range(69):
    for gx in range(69):
      x,y=min(1023,gx*G+7),min(1023,gy*G+7); c=src.get_at((x,y))[:3]
      if c[1]>150 and c[0]<110 and c[2]<110: continue
      if h.cloth and h.cloth[0]<=x<h.cloth[2] and h.cloth[1]<=y<h.cloth[3] and min(c[0],c[2])>1.35*c[1]+12 and c[2]>.6*c[0]: c=tuple(int(max(c[0],c[2])/255*k) for k in TEAM)
      hair=infront(x,y) and not chain and not(h.bare and all(l<=v<=u for l,v,u in zip(h.bare[0],c,h.bare[1])))
      hair=hair or n=="spark_plug" and y<875 and x<395 and y>700 and c[0]>200 and c[2]<110 or n=="wild_card" and c[2]>c[0]+15 or n=="home_run" and c[0]>150 and c[1]<70 and x<330 or n=="pickpocket" and sum(c)<230 and y<830 and x<370 or n=="ball_hawk" and sum(c)<240 and y<930 and x<390
      e=jaw_y(n,x); under=y>e if e is not None else y>EAR.get(n,710)
      if hair or not under:
        if cut_corner(n,x,y): continue
        if n=="bulldozer" and y>850:
          if y>968-((x-590)/215)**2*75-((gx*7)%4)*9: continue
        face[gx,gy]=c
      else:
        if chain and infront(x,y): c=None
        neck[gx,gy]=c
  # fill the neck: under the jaw, where a chain was, and further down
  for gy in range(40,N-O):
    row=[(gx,neck[gx,gy]) for gx in range(69) if neck.get((gx,gy))]
    if gy*G+7>965 or not row:
      if gy*G+7>900:
        for gx in range(69):
          if (gx,gy-1) in neck: neck[gx,gy]=neck[gx,gy-1]
      continue
    lo,hi=row[0][0],row[-1][0]
    for gx in range(int(lim(gy*G+7)//G) if gy*G+7>ys else lo,46):
      if not neck.get((gx,gy)): 
        near_=min(row,key=lambda t:abs(t[0]-gx)); neck[gx,gy]=near_[1] if gx<lo else shade(near_[1],.8)
  neck={q:c for q,c in neck.items() if c and q[0]*G+7>=lim(q[1]*G+7) and q[0]*G+7<645+(h.eyes[0]-600)*.7}
  for (gx,gy) in list(neck):   # no old dark outlines left in the middle of the neck
    c=neck[gx,gy]
    if sum(c)<110: 
      b=neck.get((gx+1,gy)) or neck.get((gx-1,gy))
      if b and sum(b)>110: neck[gx,gy]=b
  for d in(neck,face):
    for (gx,gy) in [q for q in d if (q[0]-1,q[1]) not in d]:
      if gy*G+7>ys and sum(d[gx,gy])>150 and not(d is face and any(P.inside(gx*G+7,gy*G+7,s) for s in h.front)) and (d is neck or (gx-1,gy) not in neck): d[gx,gy]=shade(d[gx,gy],.4)
  if n in ROUND:
    for (gx,gy) in [q for q in face if (q[0]-1,q[1]) not in face and 520<q[1]*G<760]: face[gx,gy]=(30,14,16)
  seen=set()
  for q0 in list(face):
    if q0 in seen: continue
    comp=[q0]; seen.add(q0)
    for (x,y) in comp:
      for dx in(-1,0,1):
        for dy in(-1,0,1):
          t=(x+dx,y+dy)
          if t in face and t not in seen: seen.add(t); comp.append(t)
    if len(comp)<14:
      for t in comp: face.pop(t)
  return face,neck
def hires(px,k,rad=.62):
  full=dict(px)
  for _ in range(3):
    for (x,y),c in list(full.items()):
      for q in((x+1,y),(x-1,y),(x,y+1),(x,y-1)): full.setdefault(q,shade(c,.85))
  w,h,d=up2(N,N,{(x+O,y+O):c for (x,y),c in full.items()}); w,h,d=up2(w,h,d)
  s=pygame.Surface((w,h))
  for q,c in d.items():
    if 0<=q[0]<w and 0<=q[1]<h: s.set_at(q,c)
  s=pygame.transform.gaussian_blur(s,1); W=round(N*G*k); s=pygame.transform.smoothscale(s,(W,W))
  a=pygame.Surface((N,N))
  for q in px: a.set_at((q[0]+O,q[1]+O),(255,255,255))
  al=smooth_alpha(pygame.transform.smoothscale(a,(W,W)),max(1,round(G*k*rad))); o=pygame.Surface((W,W),pygame.SRCALPHA)
  for i,v in enumerate(al):
    if v: o.set_at((i%W,i//W),(*s.get_at((i%W,i//W))[:3],v))
  return o
_hh={}
def pieces(n):
  if n not in _hh:
    k=.318*P.HEADS[n].scale*Z/7.68*C; f,nk=layers(n); _hh[n]=(hires(f,k),hires(nk,k,.8),k)
  return _hh[n]
LONG=set()  # heads kept high on the linemen: none in the approved look
# near pad, far pad: centre and radii; the jersey between them; where the neck sits
PADS={"defensive_line":((50,33,8.3,9),(35.5,42.5,6.3,5.8),((43,31),(53,30),(53,42),(33,42),(34,38)),(41.5,37)),
"lineman":((47.5,38.5,8.3,8.8),(66.5,43.5,6.3,5.8),((46,34),(54,34),(68,39),(69,44),(48,44)),(59.5,40))}
# the top of the jersey, from the front shoulder to the hips: one flat back, no hump
BACK={"defensive_line":((30,40),(33,37.4),(37,35),(41,33),(46,31.2),(52,30),(58,29.4),(64,29.4),(68,30)),
"lineman":((31,41.5),(34,38.6),(38,36),(43,34.4),(49,34),(55,34.6),(61,36),(66,37.6),(70,39.6))}
def pad_up(o,key):
  near_,far_,mid,_=PADS[key]; col=o.get_at((52,42) if key=="lineman" else (45,42))[:3]; OUT_=(34,24,43)
  J={}
  ell=lambda e,x,y:((x+.5-e[0])/e[2])**2+((y+.5-e[1])/e[3])**2
  for y in range(20,56):
    for x in range(25,80):
      c=o.get_at((x,y)); dark=sum(c[:3])<135; free=not c[3] or dark or (c[2]>c[0]*1.6)
      if not free: continue
      a,b=ell(near_,x,y),ell(far_,x,y)
      if y<=near_[1]+1 and a<1: J[x,y]=col
      elif b<1 and y<=far_[1]+1: J[x,y]=shade(col,.88)
      elif P.inside(x+.5,y+.5,mid): J[x,y]=col
  for (x,y) in list(J):   # a soft fold where the near pad ends
    a=ell(near_,x,y)
    if 1<=a<1.32 and y>near_[1]-4: J[x,y]=shade(col,.72)
  C_=BACK[key]
  for x in range(C_[0][0],C_[-1][0]+1):
    a,b=next((a,b) for a,b in zip(C_,C_[1:]) if a[0]<=x<=b[0]); top=round(a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0]))
    for y in range(18,top):
      c=o.get_at((x,y))
      if c[3] and (sum(c[:3])<135 or c[2]>c[0]*1.6): o.set_at((x,y),(0,0,0,0))
      J.pop((x,y),None)
    y=top
    while y<top+2 or not o.get_at((x,y))[3]:
      c=o.get_at((x,y))
      if not c[3] or sum(c[:3])<135 or c[2]>c[0]*1.6: J.setdefault((x,y),col)
      y+=1
      if y>50: break
  for q,c in J.items(): o.set_at(q,(*c,255))
  for (x,y) in J:
    for q in((x+1,y),(x-1,y),(x,y-1),(x,y+1)):
      if not o.get_at(q)[3]: o.set_at(q,(*OUT_,255))
_body=body
def body(k,p):
  B,F=_body(k,p)
  if k in PADS: B=B.copy(); pad_up(B,k)
  return B,F
def arcade2(p,key):
  n=p.value; hd=P.HEADS[n]; left=P.BODIES[key].left; m=-1 if left else 1
  ax,ay,lean,slant,tilt=POSE[key]; low=key in PADS and n not in LONG
  if low: (ax,ay),lean,slant,tilt=PADS[key][3],24,.35,7
  cv=body_hi(key,p).copy()
  if key=='cornerback': cv.fill((0,0,0,0),(0,0,35*C+3,(35+TOP)*C+1))
  cx,cy=(ax+.5)*C,(ay+TOP+1)*C
  F,K,k=pieces(n); W=F.get_width(); chin=CHIN.get(n,895); y0=int((740+O*G)*k); long=1.0+slant*.55
  bx=(520+(hd.eyes[0]-600)*.6+O*G)*k; by=(chin+O*G)*k
  T=pygame.Surface((W*2,W*2),pygame.SRCALPHA); D=pygame.Surface((W*2,W*2),pygame.SRCALPHA); q=W//2   # neck, face
  for y in range(y0,min(W,W)+30):
    sy=y0+(y-y0)/long; off=slant*(y-y0)
    if sy>=W-1: break
    dark=.98-.16*max(0,min(1,(sy-by+30)/30))
    for x in range(-40,W):
      sx=x+off
      if 0<=sx<W-1:
        v=K.get_at((int(sx),int(sy)))
        if v[3]: T.set_at((x+q,y+q),(*shade(v[:3],dark),v[3]))
  if not slant: T.fill((0,0,0,0)); T.blit(K,(q,q)); 
  D.blit(F,(q,q)); smooth=key not in('quarterback','running_back','wide_receiver')
  depth=(by-y0)*(.75 if low else 1.22 if lean>=20 else 1.12); base=pygame.Vector2(bx-slant*(depth)+q-W,y0+depth+q-W)
  if not slant: base=pygame.Vector2(bx+q-W,by+q-W)
  if smooth:
    T.fill((0,0,0,0)); V=pygame.Vector2; b=base+V(W,W); a_=math.radians(lean-tilt); ux=V(math.cos(a_),math.sin(a_)); up=V(math.sin(a_),-math.cos(a_)); r_=5.4*C
    st=START.get(n,(332,690)); p0=V((st[0]+O*G)*k+q,(st[1]+O*G)*k+q); p3=b-ux*r_-up*2; q0=V((640+(hd.eyes[0]-600)*.6+O*G)*k+q,(chin-70+O*G)*k+q); q3=b+ux*r_-up*2
    L=(p3-p0).length(); bez=lambda a,b,c,d,t:a*(1-t)**3+b*3*t*(1-t)**2+c*3*t*t*(1-t)+d*t**3
    back=[bez(p0,p0+V(.02,1)*L*.35,p3+up*L*.35,p3,i/60) for i in range(61)]; frnt=[bez(q0,q0+V(-.35,1)*12,q3+up*12,q3,i/60) for i in range(61)]
    SS=3; bx0=int(min(v.x for v in back+frnt)-6); by0=int(min(v.y for v in back+frnt)-6); w_=int(max(v.x for v in back+frnt)-bx0+12); h_=int(max(v.y for v in back+frnt)-by0+24)
    g=pygame.Surface((w_*SS,h_*SS),pygame.SRCALPHA); sk=HEAD_SKIN[p]; R_=lambda v:((v.x-bx0)*SS,(v.y-by0)*SS)
    lit=sk; drk=(int(sk[0]*.58),int(sk[1]*.44),int(sk[2]*.40)); down=ux*0-up*16
    M=26
    for i in range(M):
      u=(i+.5)/M; e0,e1=i/M,(i+1.35)/M
      f_=.62+.38*math.sin(min(1,u/.42)*math.pi/2) if u<.42 else 1-.75*((u-.42)/.58)**1.1
      e1=min(1,e1); 
      for j in range(60):
        fall=max(0,1-j/42)*.42*max(0,(u-.05)); z_=max(0,min(1,f_-fall)); col_=tuple(int(d_+(l_-d_)*z_) for l_,d_ in zip(lit,drk))
        A_=lambda t,jj: back[jj]+(frnt[jj]-back[jj])*t
        pygame.draw.polygon(g,(*col_,255),[R_(A_(e0,j)),R_(A_(e1,j)),R_(A_(e1,j+1)),R_(A_(e0,j+1))])
    pygame.draw.polygon(g,(*drk,255),[R_(p3),R_(q3),R_(q3+down),R_(p3+down)])
    for v in back: pygame.draw.circle(g,(34,20,26,255),R_(v),SS*1.7)
    for v in frnt: pygame.draw.circle(g,(34,20,26,255),R_(v),SS*1.4)
    T.blit(pygame.transform.gaussian_blur(pygame.transform.smoothscale(g,(w_,h_)),1),(bx0,by0))
  if tilt: T,D=(pygame.transform.rotozoom(s,-tilt,1) for s in(T,D)); base=base.rotate(tilt)
  if left: T,D=(pygame.transform.flip(s,1,0) for s in(T,D)); base.x=-base.x
  px=round(cx-base.x-T.get_width()/2); py=round(cy+.6*C-base.y-T.get_height()/2)
  rx,ry=(5.4*C,2.9*C) if lean<20 else (5.5*C,2.7*C); th=math.radians(lean); co,si=math.cos(th),math.sin(th)
  bb=T.get_bounding_rect()
  for y in range(bb.top,bb.bottom):
    for x in range(bb.left,bb.right):
      v=T.get_at((x,y))
      if v[3]:
        dx,dy=m*(px+x-cx),py+y-cy; u,w=dx*co+dy*si,-dx*si+dy*co
        if w>(ry*math.sqrt(1-(u/rx)**2) if abs(u)<rx else -2): T.set_at((x,y),(0,0,0,0))
  sh=pygame.Surface(cv.get_size(),pygame.SRCALPHA); sh.blit(pygame.mask.from_surface(D,120).to_surface(setcolor=(20,10,40,150),unsetcolor=(0,0,0,0)),(px,py+9)); sh=pygame.transform.gaussian_blur(sh,5)
  a=cv.copy(); a.blit(sh,(0,0))
  for y in range(int(cy-60),int(cy+130)):
    for x in range(cv.get_width()):
      al=cv.get_at((x,y))[3]
      if al==255: cv.set_at((x,y),a.get_at((x,y)))
  def arc_(wd,c0,c1,grow=1,down=0,s0=0,s1=180,beads=False):
    S=4; s=pygame.Surface((200*S,200*S),pygame.SRCALPHA)
    for i in range(s0,s1+1,9 if beads else 3):
      t=math.radians(i); u,w=rx*grow*math.cos(t),ry*(grow if not beads else 1.9)*math.sin(t)+down
      x,y=100+m*(u*co-w*si),100+u*si+w*co; g=(math.cos(t)+1)/2; pos=(x*S,y*S)
      if beads: pygame.draw.circle(s,(40,24,20),pos,16); pygame.draw.circle(s,c1,pos,12); pygame.draw.circle(s,c0,(pos[0]-2,pos[1]-4),6)
      else: pygame.draw.circle(s,(*(int(a_*(1-g)+b_*g) for a_,b_ in zip(c0,c1)),255),pos,wd*S/2)
    cv.blit(pygame.transform.smoothscale(s,(200,200)),(round(cx)-100,round(cy)-100))
  # near shoulder covers the root of a leaning neck
  cv.blit(T,(px,py))
  arc_(7.5,(34,24,43),(34,24,43)); arc_(5,P.TRIM,P.TRIM_LIGHT,1,1)
  if n in("moneybags","iron_man"):
    arc_(0,*(((255,216,92),(186,116,22)) if n=="moneybags" else ((214,220,230),(104,110,128))),1.12,4,beads=True)
  cv.blit(D,(px,py))
  f=body_hi(key,p,True)
  if f:
    g=pygame.Surface(cv.get_size(),pygame.SRCALPHA); g.blit(D,(px,py)); g.blit(T,(px,py)); keep=pygame.mask.from_surface(g,10)
    for y in range(cv.get_height()):
      for x in range(cv.get_width()):
        v=f.get_at((x,y))
        if v[3] and (keep.get_at((x,y)) or n in("moneybags","iron_man") and y<cy+30): cv.set_at((x,y),cv.get_at((x,y)).lerp(pygame.Color(*v[:3],255),v[3]/255))
  if key=="defensive_back": cv=pygame.transform.flip(cv,1,0)
  return cv
def job2(a): s=arcade2(Perk(a[0]),a[1]); return a,s.get_size(),pygame.image.tobytes(s,"RGBA")
def render(A):
  from concurrent.futures import ProcessPoolExecutor
  with ProcessPoolExecutor(7) as ex: return {a:pygame.image.frombuffer(b,z,"RGBA").copy() for a,z,b in ex.map(job2,list(dict.fromkeys(A)))}
OFFENSE=("quarterback","running_back","wide_receiver","lineman"); DEFENSE=("defensive_line","linebacker","cornerback","defensive_back")
if __name__=="__main__":
  out=sys.argv[1]; names=list(HEAD_SKIN); BG=(68,76,84)
  R=render([(n,k) for i,n in enumerate(names) for k in(OFFENSE if i<10 else DEFENSE)])
  for title,sel,poses in(("offense",names[:10],OFFENSE),("defense",names[10:],DEFENSE)):
    W=pygame.Surface((8*330,5*430)); W.fill(BG)
    for i,n in enumerate(sel):
      for j,k in enumerate(poses): W.blit(pygame.transform.smoothscale(R[n,k],(400,456)),(((i%2)*4+j)*330-40,(i//2)*430-15))
    pygame.image.save(W,os.path.join(out,f"approved-{title}.png"))
