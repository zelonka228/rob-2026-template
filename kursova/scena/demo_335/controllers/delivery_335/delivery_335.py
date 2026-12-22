"""Кур'єр 3-3-5. Контролер руху: одометрія коліс + опціональна камера.
Supervisor використовується ТІЛЬКИ як суддя, а не для навігації чи пошуку зони.
"""
from controller import Supervisor
from pathlib import Path
from collections import deque
from math import sin,cos,atan2,hypot,pi
import csv,json,os

r=Supervisor()
STEP=int(r.getBasicTimeStep())
WHEEL,BASE=.020,.052
start_time=r.getTime()
graph=json.loads(Path(__file__).with_name('graph.json').read_text())
xy={k:tuple(a*graph['cell_m'] for a in v) for k,v in graph['nodes'].items()}
adj={k:[] for k in xy}
for a,b in graph['edges']:adj[a].append(b);adj[b].append(a)
wheels=[r.getDevice(side+' wheel motor') for side in ('left','right')]
enc=[r.getDevice(side+' wheel sensor') for side in ('left','right')]
for w,e in zip(wheels,enc):w.setPosition(float('inf'));w.setVelocity(0);e.enable(STEP)
gyro=r.getDevice("gyro")
gyro.enable(STEP)  # штатний e-puck: кут потрібен обом версіям
devices={r.getDeviceByIndex(i).getName() for i in range(r.getNumberOfDevices())}
cam=r.getDevice('zone_rgb') if 'zone_rgb' in devices else None
if cam:cam.enable(STEP)
OUT=os.environ.get('ROBOT12_TRACE')
f=open(OUT,'w',newline='',encoding='utf-8') if OUT else None
log=csv.writer(f) if f else None
if log:log.writerow('time_s action x_odom y_odom x_ref y_ref R G B clearance_m'.split())
def emit(kind,**d):print(json.dumps(dict(event=kind,t=round(r.getTime(),3),**d),ensure_ascii=False),flush=True)
def wrap(a):return (a+pi)%(2*pi)-pi
def clamp(x,a,b):return max(a,min(b,x))
def bfs(src,dest,forbidden):
 q=deque([(src,[src])]);seen={src}|forbidden
 while q:
  n,p=q.popleft()
  if n==dest:return p
  for k in adj[n]:
   if k not in seen:seen.add(k);q.append((k,p+[k]))
 return []
def rgb():
 if not cam:return None
 frame=cam.getImage()
 if not frame:return None
 w,h=cam.getWidth(),cam.getHeight(); cols=[]
 for j in range(h//2-1,h//2+2):
  for i in range(w//2-1,w//2+2):
   cols.append((cam.imageGetRed(frame,w,i,j),cam.imageGetGreen(frame,w,i,j),cam.imageGetBlue(frame,w,i,j)))
 return tuple(sorted(px[c] for px in cols)[4] for c in range(3))
def hazard(p):return p is not None and p[0]>75 and p[0]>1.65*max(1,p[1]) and p[0]>1.65*max(1,p[2])
# ---- Незалежний суддя. Координати зони не передаються планувальнику.
node=r.getSelf(); minimum=float('inf')
def judge():
 global minimum
 x,y,_=node.getPosition()
 gap=hypot(max(abs(x)-.070,0),max(abs(y)-.075,0))-.039
 minimum=min(minimum,gap)
 return x,y,gap
# Контролер використовує лише відомий старт, енкодери, топологію та RGB.
x,y=xy['A']; ang=0.; last=None
distance=0.; blocked=set(); here='A'; to=None; phase='forward'; prev_time=0.0
def drive(v,om):
 l=(v-om*BASE/2)/WHEEL; rr=(v+om*BASE/2)/WHEEL
 scale=max(1,abs(l)/6.0,abs(rr)/6.0)
 wheels[0].setVelocity(l/scale);wheels[1].setVelocity(rr/scale)
def finish(result,**kw):
 drive(0,0);emit('END',result=result,distance_m=round(distance,4),min_clearance_m=round(minimum,5),**kw)
emit('BEGIN',camera=bool(cam),origin='demonstration')
while r.step(STEP)!=-1:
 t=r.getTime(); ev=[e.getValue() for e in enc]
 if last is None:last=ev
 dl,dr=[(u-v)*WHEEL for u,v in zip(ev,last)];last=ev
 ds=(dr+dl)/2
 # Штатна таблиця Gyro e-puck: ±100000 відліків при ±13.315805 рад/с.
 da=gyro.getValues()[2]*13.315805/100000*(STEP/1000)
 x+=ds*cos(ang+da/2);y+=ds*sin(ang+da/2);ang=wrap(ang+da);distance+=abs(ds)
 color=rgb();gx,gy,clear=judge()
 if log:log.writerow([round(t,3),phase+':'+str(to),round(x,5),round(y,5),round(gx,5),round(gy,5),*(color or ('','','')),round(clear,5)])
 if clear<=0:
  finish('forbidden_entry',x=round(gx,4),y=round(gy,4));break
 if t-start_time>=120:
  finish('timeout',x=round(gx,4),y=round(gy,4));break
 if t<.192:continue
 if to is None:
  if here=='B':
   ok=hypot(gx-xy['B'][0],gy-xy['B'][1])<.045
   finish('delivered' if ok else 'missed_goal',x=round(gx,4),y=round(gy,4));break
  path=bfs(here,'B',blocked)
  if len(path)<2:
   finish('no_route');break
  to=path[1];phase='forward'
  emit('ROUTE',at=here,next=to,route=path)
 tx,ty=xy[to];gap=hypot(tx-x,ty-y)
 if gap<.0045:
  drive(0,0)
  if phase=='back':emit('RETURN',to=to)
  here=to;to=None;phase='forward';continue
 sign=-1 if phase=='back' else 1
 target_ang=atan2(ty-y,tx-x)+(pi if sign<0 else 0)
 err=wrap(target_ang-ang)
 if phase=='forward' and abs(err)<.12 and gap>.065 and hazard(color):
  # Якщо вузол уже ближче ніж 6,5 см, камера бачить наступну клітинку,
  # а не ту, до якої зараз прямуємо: не позначаємо сусідню клітинку хибно.
  emit('RED',at=here,blocked=to,rgb=color,clearance_m=round(clear,5),odom_x=round(x,4))
  blocked.add(to);to=here;phase='back';drive(0,0);continue
 v=min(.075,2.5*gap)*sign if abs(err)<.16 else 0.
 om=clamp(4.5*err,-3.2,3.2)
 drive(v,om)
if f:f.close()
