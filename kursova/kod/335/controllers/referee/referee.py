"""Independent Supervisor: no access to planner decisions or navigation odometry."""
from controller import Supervisor
import os,sys,json,csv,math,datetime
from pathlib import Path
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from model import read_map,reference,walls
from math import hypot
r=Supervisor();step=int(r.getBasicTimeStep());run=Path(os.environ["ROB335_TRIAL"])
g=read_map(run/"graph.json");t=json.loads((run/"trial.json").read_text(encoding="utf-8"));s=g["cell_m"];xy={k:(x*s,y*s) for k,(x,y) in g["nodes"].items()}
zones=[t["zones"]["camera_zone"],t["zones"]["known_zone"]];reference_nodes,reference_m=reference(g,zones);edges={frozenset(e) for e in g["edges"]}
robot=r.getFromDef("COURIER");robot.enableContactPointsTracking(step,True)
wall_ids={r.getFromDef("WALL_"+str(i).zfill(3)).getId():i for i in range(len(walls(g)))}
wall_boxes={r.getFromDef("WALL_"+str(i).zfill(3)).getId():box for i,box in enumerate(walls(g))}
zones_xy=[r.getFromDef(n).getField("translation").getSFVec3f()[:2] for n in ["Z0","Z1"]]
for lab,actual in zip(zones,zones_xy):
    assert hypot(actual[0]-xy[lab][0],actual[1]-xy[lab][1])<.00001, "physical and logical forbidden-zone mismatch"
trajectory=(run/"trajectory.csv").open("w",encoding="utf-8",newline="");cw=csv.writer(trajectory);cw.writerow("t_s x_m y_m zone_margin_m wall_ids nearby_node".split())
ef=(run/"judge.jsonl").open("w",encoding="utf-8",buffering=1)
def ev(event,**data):ef.write(json.dumps(dict(t_s=round(r.getTime(),3),event=event,**data))+'\n')
path=[];contacts=0;prev_walls=set();min_clear=9999.;dist_physical=0.;previous=None;park=0;result=None;radius=.039
def closest(x,y):
    k=min(xy,key=lambda n:hypot(x-xy[n][0],y-xy[n][1]));return k if hypot(x-xy[k][0],y-xy[k][1])<min(.04,.23*s) else None
def zone_margin(x,y):
    return min(hypot(max(abs(x-i)-s*.39,0),max(abs(y-j)-s*.39,0))-radius for i,j in zones_xy)
ev("start",reference_nodes=reference_nodes,reference_m=reference_m,zone_nodes=zones)
while r.step(step)!=-1:
    x,y,z=robot.getPosition();tm=r.getTime(); gap=zone_margin(x,y);min_clear=min(min_clear,gap)
    if previous:dist_physical+=hypot(x-previous[0],y-previous[1])
    previous=(x,y)
    # Webots reports the contacted part of the courier as node_id, not the other body.
    # Classify actual ODE contacts in world coordinates against bounded, named wall boxes.
    # Floor/wheel contacts at zв‰€0 cannot pass the height test; never infer a touch just from center distance.
    touch=set(); evidence={}
    for cp in robot.getContactPoints(True):
        px,py,pz=cp.getPoint()
        if not .001 < pz < .054: continue
        for wid,(wx,wy,ww,wh) in wall_boxes.items():
            if abs(px-wx)<=ww/2+.0008 and abs(py-wy)<=wh/2+.0008:
                touch.add(wid);evidence[wid]={"point_xyz":[round(px,7),round(py,7),round(pz,7)],"courier_part_id":cp.getNodeId()}
    for i in sorted(touch-prev_walls): contacts+=1;ev("wall_contact",wall=f"WALL_{wall_ids[i]:03}",count=contacts,wall_node_id=i,**evidence[i])
    prev_walls=touch
    node=closest(x,y)
    if node and (not path or node!=path[-1]):path.append(node);ev("node",node=node)
    cw.writerow([f"{tm:.3f}",f"{x:.7f}",f"{y:.7f}",f"{gap:.7f}",";".join(str(i) for i in sorted(touch)),node or ""])
    if contacts:result="wall_contact"
    elif gap<=0:result="forbidden_entry"
    elif node=="B" and hypot(x-xy["B"][0],y-xy["B"][1])<=.014:
        park+=1
        if park>=10: result="finish"
    else:park=0
    if not result and tm>150:result="timeout"
    if result:break
if result:
    adj_ok=all(frozenset((a,b)) in edges for a,b in zip(path,path[1:]))
    walked=sum(hypot(xy[a][0]-xy[b][0],xy[a][1]-xy[b][1]) for a,b in zip(path,path[1:]))
    optimal=bool(path and path[0]=="A" and path[-1]=="B" and adj_ok and not set(path)&set(zones) and abs(walked-reference_m)<.00001)
    if result=="finish":result="delivered" if optimal else "nonoptimal_or_invalid_route"
    summary={"date_local":datetime.datetime.now().astimezone().isoformat(timespec="seconds"),"origin":t["origin"],"map_status":t["map_status"],"trial":t["trial"],"configuration":t["config"],"seed":t["seed"],"offset_m":t["offset_m"],"zones":zones,"known_to_planner":t["known_to_planner"],"judge_result":result,"success":result=="delivered","time_s":round(r.getTime(),3),"min_clearance_m":round(min_clear,7),"wall_contact_episodes":contacts,"observed_nodes":path,"reference_nodes":reference_nodes,"sequence_exact":path==reference_nodes,"equally_short_legal":optimal,"graph_distance_m":round(walked,6),"reference_m":round(reference_m,6),"ground_distance_m":round(dist_physical,6),"goal_error_m":round(hypot(x-xy["B"][0],y-xy["B"][1]),6)}
    ev("final",**summary);(run/"result.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print("JUDGE",result,"t=",summary["time_s"],"path","-".join(path),flush=True)
trajectory.close();ef.close()
if result:
    if t["interactive"]:r.simulationSetMode(r.SIMULATION_MODE_PAUSE)
    else:r.simulationQuit(0)
