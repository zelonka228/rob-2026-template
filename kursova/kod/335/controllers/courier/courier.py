"""Physical e-puck controller; no Supervisor rights or true-position reads."""
from controller import Robot
import os,sys,json,math,heapq
from pathlib import Path
run=Path(os.environ["ROB335_TRIAL"]); g=json.loads((run/"graph.json").read_text(encoding="utf-8"))
from math import sin,cos,atan2,hypot,pi
robot=Robot(); step=int(robot.getBasicTimeStep()); scale=g["cell_m"]; p={k:(x*scale,y*scale) for k,(x,y) in g["nodes"].items()}; adj={k:[] for k in p}
for a,b in g["edges"]: adj[a].append(b);adj[b].append(a)
log=(run/"robot.jsonl").open("w",encoding="utf-8",buffering=1)
def emit(event,**kw):log.write(json.dumps(dict(t_s=round(robot.getTime(),3),event=event,**kw))+'\n')
mot=[robot.getDevice(s+" wheel motor") for s in ("left","right")];enc=[robot.getDevice(s+" wheel sensor") for s in ("left","right")]
for m,e in zip(mot,enc):m.setPosition(float("inf"));m.setVelocity(0);e.enable(step)
gy=robot.getDevice("gyro");gy.enable(step);cam=robot.getDevice("zone_rgb");cam.enable(step)
def color():
    pix=cam.getImage()
    if not pix:return [0,0,0]
    w,h=cam.getWidth(),cam.getHeight()
    return [sorted(fn(pix,w,i,j) for i in range(w//2-1,w//2+2) for j in range(h//2-1,h//2+2))[4] for fn in (cam.imageGetRed,cam.imageGetGreen,cam.imageGetBlue)]
def hazard(rgb):
    r,g,b=rgb;return r>cal["rgb_red_min"] and r>cal["rgb_red_ratio"]*max(1,g,b)
def wrap(a):return (a+pi)%(2*pi)-pi
def drive(v,om):
    left=(v-om*.052/2)/.020;right=(v+om*.052/2)/.020;k=max(1,abs(left)/6,abs(right)/6)
    mot[0].setVelocity(left/k);mot[1].setVelocity(right/k)
def route(src,dst,blocked):
    heap=[(0,[src])];done=set()
    while heap:
        d,path=heapq.heappop(heap);a=path[-1]
        if a in done:continue
        done.add(a)
        if a==dst:return path
        for b in adj[a]:
            if b not in done and b not in blocked:
                heapq.heappush(heap,(d+hypot(p[a][0]-p[b][0],p[a][1]-p[b][1]),path+[b]))
    return []
# Known fixed closure from the scenario card; the movable closure is detected, not provided to the navigation planner.
nav=json.loads((run/"nav.json").read_text(encoding="utf-8"));cal=nav["parameters"];blocked=set(nav["known_zones"]);mode=nav["mode"]
goals=["B"] if mode!="detour" else [nav["via"],"B"]
here="A";target=None;back=False;x,y=p["A"];theta=0.;last=None;red_count=0
emit("start",known_closures=sorted(blocked),mode=mode)
while robot.step(step)!=-1:
    vals=[e.getValue() for e in enc];last=vals if last is None else last
    ds=sum((u-v)*.020 for u,v in zip(vals,last))/2;last=vals
    da=gy.getValues()[2]*13.315805/100000*step/1000
    x+=ds*cos(theta+da/2); y+=ds*sin(theta+da/2); theta=wrap(theta+da)
    if robot.getTime()<.192:continue
    if mode=="wall":
        # Test-only: direct the wheels toward a closed side of the start cell.
        err=wrap(nav["wall_heading"]-theta);drive(.06 if abs(err)<.13 else 0.,max(-3.1,min(3.1,4.4*err)));continue
    if target is None:
        if here==goals[0]:
            goals.pop(0)
            if not goals:drive(0,0);emit("parked",at=here);break
        u=route(here,goals[0],blocked if mode!="zone" else set())
        if len(u)<2:drive(0,0);emit("stalled",at=here);break
        target=u[1];back=False;red_count=0;emit("plan",at=here,to=target,plan=u)
    tx,ty=p[target];dist=hypot(tx-x,ty-y)
    if dist<.004:drive(0,0);here=target;target=None;continue
    angle=atan2(ty-y,tx-x)+(pi if back else 0); err=wrap(angle-theta)
    rgb=color();red_count=red_count+1 if hazard(rgb) and abs(err)<.13 and not back else 0
    if mode!="zone" and red_count>=cal["consecutive_red_frames"] and dist>.06:
        blocked.add(target);emit("red_detected",at=here,rejected=target,rgb=rgb,blocked=sorted(blocked))
        target=here;back=True;red_count=0;drive(0,0);continue
    v=min(cal["speed_m_s"],2.4*dist)*(-1 if back else 1) if abs(err)<.16 else 0.
    drive(v,max(-3.1,min(3.1,4.4*err)))
log.close()
