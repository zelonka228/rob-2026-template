"""Launch one real Webots run; preserves snapshots and separates engineering from personal evidence."""
import argparse,os,sys,json,csv,hashlib,shutil,subprocess,math,datetime,platform
from pathlib import Path
from model import read_map,check_conditions,world,reference
ROOT=Path(__file__).resolve().parent
def stamp():return datetime.datetime.now().astimezone().strftime("%Y%m%d_%H%M%S_%f")
def table(home):
    rows=[]
    for d in sorted(home.glob("*/result.json")):
        v=json.loads(d.read_text(encoding="utf-8"));v["log_path"]=d.parent.name;rows.append(v)
    if not rows: return
    fields=["date_local","trial","configuration","seed","offset_m","zones","judge_result","success","time_s","min_clearance_m","wall_contact_episodes","observed_nodes","reference_nodes","sequence_exact","equally_short_legal","graph_distance_m","reference_m","ground_distance_m","log_path","origin","map_status"]
    with (home/"table_3_5_all_attempts.csv").open("w",encoding="utf-8-sig",newline="") as a:
        w=csv.DictWriter(a,fieldnames=fields,extrasaction="ignore");w.writeheader()
        for v in rows:w.writerow({k:(" > ".join(map(str,n)) if isinstance(n,list) else n) for k,n in v.items()})
    success=[v for v in rows if v["success"]]
    stats=dict(n=len(rows),successes=len(success),success_fraction=len(success)/len(rows),mean_time_all_s=sum(v["time_s"] for v in rows)/len(rows),mean_time_success_s=(sum(v["time_s"] for v in success)/len(success) if success else None),repeated_trial_ids=len(rows)-len({v["trial"] for v in rows}),warning="All completed attempts are retained. For the final series state inclusion rules; do not substitute retries or combine distinct map revisions.")
    (home/"summary_all_attempts.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--trial",type=int);parser.add_argument("--personal",action="store_true");parser.add_argument("--interactive",action="store_true");parser.add_argument("--fault",choices=["normal","zone","wall","detour"],default="normal");parser.add_argument("--check",action="store_true")
    args=parser.parse_args();g=read_map(ROOT/"graph.json");configs=json.loads((ROOT/"scenarios.json").read_text(encoding="utf-8-sig"))
    for arr in configs["trials"]:
        nm,sd,dx,dy=arr;check_conditions(g,{"zones":configs["variants"][nm]})
    if args.check:
        deg={k:0 for k in g["nodes"]}
        for a,b in g["edges"]:deg[a]+=1;deg[b]+=1
        print("Nodes:",len(deg),"Edges:",len(g["edges"]),"Cul-de-sacs (excluding A/B):",sorted(n for n,d in deg.items() if d==1 and n not in ("A","B")))
        full,dist=reference(g,[]);print("Unrestricted:",full,round(dist,5),"m; step",g["cell_m"],"m")
        for nm,zones in configs["variants"].items():print(nm,zones,reference(g,zones.values()))
        return 0
    idx=args.trial or int(input("Trial number [1..10]: "))
    if not 1<=idx<=len(configs["trials"]): raise ValueError("Trial number out of range")
    origin="assistant_engineering_QA" if not args.personal else "manual_student_run"
    if args.personal and (configs["map_status"]=="engineering_example" or args.fault!="normal"):raise ValueError("This is only an engineering example / fault injection, not a personal assessment run. First author the final map and set map_status to student_design or student_sketch_implemented_with_assistance.")
    if args.personal:input("Press ENTER personally to launch the selected trial. It will start paused; press Play in Webots. ")
    nm,sd,dx,dy=configs["trials"][idx-1];zz=configs["variants"][nm];interactive=args.interactive or args.personal
    t=dict(trial=idx,config=nm,seed=sd,offset_m=[dx,dy],zones=zz,origin=origin,interactive=interactive,map_status=configs["map_status"],fault=args.fault,known_to_planner=configs.get("known_to_planner",{}).get(nm,[zz["known_zone"]]))
    check_conditions(g,t);wexe=os.environ.get("WEBOTS_EXE") or shutil.which("webots")
    if not wexe and platform.system()=="Windows":
        for cand in [Path.home()/"AppData/Local/Programs/Webots/msys64/mingw64/bin/webots.exe",Path(os.environ.get("ProgramFiles","C:/Program Files"))/"Webots/msys64/mingw64/bin/webots.exe"]:
            if cand.is_file():wexe=str(cand);break
    if not wexe:raise RuntimeError("Set WEBOTS_EXE to Webots R2025a executable")
    group=ROOT/("personal_runs" if args.personal else "engineering_runs");folder=group/(str(idx).zfill(2)+"_"+args.fault+"_"+stamp());folder.mkdir(parents=True,exist_ok=False)
    version=hashlib.sha256((ROOT/"graph.json").read_bytes()).hexdigest()[:12]
    work=ROOT/"worlds";work.mkdir(exist_ok=True);scene=work/("lab_"+version+"_"+folder.name+".wbt");scene.write_text(world(g,t),encoding="utf-8")
    (folder/"trial.json").write_text(json.dumps(t,indent=2),encoding="utf-8");shutil.copyfile(ROOT/"graph.json",folder/"graph.json");shutil.copyfile(scene,folder/"scene.wbt")
    neighbors={b if a=="A" else a for a,b in g["edges"] if a=="A" or b=="A"};a=g["nodes"]["A"];free_dirs={(g["nodes"][n][0]-a[0],g["nodes"][n][1]-a[1]) for n in neighbors}; test_dirs=[v for v in [(0,-1),(-1,0),(0,1),(1,0)] if v not in free_dirs]
    nav=dict(known_zones=configs.get("known_to_planner",{}).get(nm,[zz["known_zone"]]),mode=args.fault)
    if args.fault=="detour":
        allowed_path=reference(g,zz.values())[0]
        possible=[k for k in g["nodes"] if k not in set(allowed_path)|set(zz.values())]
        if not possible:raise ValueError("No legal alternate node for detour control")
        nav["via"]=next((k for k in possible if k.startswith("D")),possible[0])
    if args.fault=="wall":
        if not test_dirs:raise ValueError("No adjoining wall at start")
        nav["wall_heading"]=math.atan2(test_dirs[0][1],test_dirs[0][0])
    params=json.loads((ROOT/"parameters.json").read_text(encoding="utf-8-sig"))
    if not (.01<=params["speed_m_s"]<=.10 and 1<=params["rgb_red_min"]<=255 and 1.<params["rgb_red_ratio"]<5 and isinstance(params["consecutive_red_frames"],int) and 1<=params["consecutive_red_frames"]<=8):raise ValueError("Invalid navigation calibration settings")
    nav["parameters"]=params
    (folder/"nav.json").write_text(json.dumps(nav),encoding="utf-8")
    contents=[ROOT/"graph.json",ROOT/"scenarios.json",ROOT/"parameters.json",ROOT/"run.py",ROOT/"model.py",ROOT/"controllers/courier/courier.py",ROOT/"controllers/referee/referee.py"]
    fingerprints={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in contents}
    (folder/"manifest.json").write_text(json.dumps(dict(host=platform.system(),date_local=datetime.datetime.now().astimezone().isoformat(),origin=origin,sha256=fingerprints,scene_sha256=hashlib.sha256(scene.read_bytes()).hexdigest()),indent=2),encoding="utf-8")
    env=os.environ.copy();env["PATH"]=str(Path(sys.executable).parent)+os.pathsep+env.get("PATH","");env["ROB335_TRIAL"]=str(folder)
    flags=["--mode=pause"] if interactive else ["--mode=fast","--batch","--minimize"]
    print("Starting "+str(scene)+"\nEvidence: "+str(folder),flush=True)
    with (folder/"webots.log").open("wb") as log: proc=subprocess.run([wexe,*flags,"--stdout","--stderr",str(scene)],env=env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    if not (folder/"result.json").is_file():print("No judge verdict: trial incomplete. See "+str(folder));return 2
    v=json.loads((folder/"result.json").read_text(encoding="utf-8"));print("Judge:",v["judge_result"],v["time_s"],"s, wall contacts",v["wall_contact_episodes"],"   ",v["observed_nodes"]);table(group)
    return 0
if __name__=="__main__":sys.exit(main())
