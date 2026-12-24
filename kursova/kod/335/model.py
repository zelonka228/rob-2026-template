"""Model for an orthogonal e-puck practice maze (coordinates in grid cells)."""
from math import hypot, inf
from collections import deque
import json,re
from pathlib import Path
def read_map(path):
    g=json.loads(Path(path).read_text(encoding="utf-8-sig")); s=g["cell_m"]; nodes=g["nodes"]
    if not 0.16<=s<=0.45: raise ValueError("cell_m should be 0.16..0.45 m")
    if not {"A","B"} <= nodes.keys() or len(nodes)!=len(set(map(tuple,nodes.values()))): raise ValueError("A/B missing or duplicate coordinates")
    for n,p in nodes.items():
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',n) or len(p)!=2 or not all(isinstance(k,int) for k in p): raise ValueError("Use unique labels and integer grid coordinates")
    adj={n:set() for n in nodes}
    for a,b in g["edges"]:
        p,q=nodes[a],nodes[b]
        if abs(p[0]-q[0])+abs(p[1]-q[1])!=1 or b in adj[a]: raise ValueError("Each unduplicated edge must join neighboring grid cells: "+str((a,b)))
        adj[a].add(b);adj[b].add(a)
    seen={"A"}; q=deque(seen)
    while q:
        for v in adj[q.popleft()]-seen: seen.add(v);q.append(v)
    if len(seen)!=len(nodes): raise ValueError("Disconnected areas")
    if sum(len(a)==1 for k,a in adj.items() if k not in ("A","B"))<2: raise ValueError("Need at least two cul-de-sacs besides A/B")
    return g
def reference(g,forbidden):
    """Independent all-pairs min-plus distances followed by optimum-path reconstruction."""
    nodes=g["nodes"]; s=g["cell_m"]; names=sorted(set(nodes)-set(forbidden)); d={(a,b):(0 if a==b else inf) for a in names for b in names}; nbr={a:[] for a in names}
    for a,b in g["edges"]:
        if a in nbr and b in nbr:
            w=hypot(nodes[a][0]-nodes[b][0],nodes[a][1]-nodes[b][1])*s
            d[a,b]=d[b,a]=w;nbr[a].append((b,w));nbr[b].append((a,w))
    for k in names:
        for a in names:
            for b in names: d[a,b]=min(d[a,b],d[a,k]+d[k,b])
    if "A" not in nbr or "B" not in nbr or d["A","B"]==inf: raise ValueError("No legal A-B route")
    p=["A"]
    while p[-1]!="B":
        a=p[-1]; p.append(min(b for b,w in nbr[a] if abs(d[a,"B"]-(w+d[b,"B"]))<1e-8))
    return p,d["A","B"]
def check_conditions(g,trial):
    zones=trial["zones"]; k=[zones["camera_zone"],zones["known_zone"]]
    if len(set(k))!=2 or set(k)&{"A","B"} or not set(k)<=g["nodes"].keys():raise ValueError("Specify two distinct valid nonterminal zones")
    normal=reference(g,[])[1]; legal=reference(g,k)[1]
    if legal<=normal+1e-8: raise ValueError("At least one zone must cut the unrestricted shortest path: for this lab, every direct shortest route must be blocked")
def walls(g):
    one=g["cell_m"];coords=g["nodes"];pos={tuple(p):name for name,p in coords.items()}
    edges={tuple(sorted(p)) for p in g["edges"]}; raw=set()
    for a,(i,j) in coords.items():
        for di,dj in [(1,0),(-1,0),(0,1),(0,-1)]:
            b=pos.get((i+di,j+dj))
            if b and tuple(sorted((a,b))) in edges:continue
            raw.add((2*i+di,2*j+dj,bool(di)))
    return [(x*one/2,y*one/2,.009 if v else one+.009,one+.009 if v else .009) for x,y,v in sorted(raw)]
def world(g,t):
    scale=g["cell_m"]; n={k:(p[0]*scale,p[1]*scale) for k,p in g["nodes"].items()}; xs,ys=zip(*n.values())
    cx=(max(xs)+min(xs))/2;cy=(max(ys)+min(ys))/2;sx=max(xs)-min(xs)+scale*1.4;sy=max(ys)-min(ys)+scale*1.4
    a,b=n["A"];dx,dy=t["offset_m"]
    lines=['#VRML_SIM R2025a utf8','EXTERNPROTO "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects/robots/gctronic/e-puck/protos/E-puck.proto"',f'WorldInfo {{ basicTimeStep 32 randomSeed {t["seed"]} title "Cargo 335 | scenario {t["config"]}" }}',f'Viewpoint {{ orientation -0.577350269 0.577350269 0.577350269 2.094395102 position {cx} {cy} {max(sx,sy)*1.95} fieldOfView 0.86 }}','Background { skyColor [ 0.20 0.23 0.28 ] }','DirectionalLight { direction -0.3 0.3 -1 intensity 1 ambientIntensity 0.7 castShadows FALSE }']
    def box(name,x,y,z,w,h,d,color,solid=False,red=False):
        geo=f'Box {{ size {w:.6f} {h:.6f} {d:.6f} }}'
        em=' emissiveColor 0.72 0 0 emissiveIntensity 0.65' if red else ''
        end=f' name "{name}" boundingObject {geo}' if solid else ''
        return f'DEF {name} {"Solid" if solid else "Pose"} {{ translation {x:.6f} {y:.6f} {z:.6f} children [ Shape {{ appearance PBRAppearance {{ baseColor {color} roughness 1 metalness 0 {em} }} geometry {geo} }} ] {end} }}'
    lines.append(box("FLOOR",cx,cy,-.012,sx,sy,.024,"0.77 0.77 0.73",True))
    for nm,k,col,red in [("START","A","0.08 0.23 0.81",False),("GOAL","B","0.08 0.65 0.31",False),("Z0",t["zones"]["camera_zone"],"0.95 0.015 0.01",True),("Z1",t["zones"]["known_zone"],"0.95 0.015 0.01",True)]:
        lines.append(box(nm,*n[k],.0004,scale*.78,scale*.78,.0006,col,red=red))
    for i,(x,y,w,h) in enumerate(walls(g)):lines.append(box(f"WALL_{i:03}",x,y,.026,w,h,.052,"0.23 0.29 0.35",True))
    lines.append(f'DEF COURIER E-puck {{ name "delivery" translation {a+dx:.6f} {b+dy:.6f} 0 rotation 0 0 1 0 controller "courier" supervisor FALSE turretSlot [ DEF PARCEL Pose {{ translation -0.003 0 0.013 children [ Shape {{ appearance PBRAppearance {{ baseColor 0.82 0.48 0.10 roughness 1 metalness 0 }} geometry Box {{ size 0.033 0.028 0.024 }} }} ] }} Camera {{ name "zone_rgb" translation 0.047 0 0.006 rotation 0 1 0 0.55 width 16 height 12 fieldOfView 0.40 near 0.005 noise 0.002 }} ] }}')
    lines.append('DEF REFEREE Robot { supervisor TRUE controller "referee" name "route_referee" }')
    return '\n'.join(lines)+'\n'
