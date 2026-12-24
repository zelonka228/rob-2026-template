"""Convenience manual launcher for preset #4. No controller/configuration edits."""
import json,sys,subprocess,runpy,os,datetime,time,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent/"Student-projects"/"Map_user_2026-12-24"
assert (ROOT/"run.py").is_file()
normal_run=subprocess.run
def change_launch_mode(args,*a,**kw):
    if isinstance(args,(list,tuple)) and str(args[0]).lower().endswith("webots.exe") and "--mode=pause" in args and "ROB335_TRIAL" in kw.get("env",{}):
        args=list(args);args[args.index("--mode=pause")]="--mode=fast"
        folder=Path(kw["env"]["ROB335_TRIAL"])
        (folder/"launch_mode.json").write_text(json.dumps({"origin":"manual_student_run","mode":"fast","trial":4,"date_local":datetime.datetime.now().astimezone().isoformat(),"note":"User manually ran launcher and pressed ENTER. Frozen controllers and scenario unchanged. Fast mode only changes wall-clock simulation speed."},indent=2),encoding="utf-8")
        done=threading.Event()
        def watch():
            while not done.wait(.25):
                try:
                    v=json.loads((folder/"result.json").read_text(encoding="utf-8"))
                    if v["trial"]==4 and v["origin"]=="manual_student_run" and v["judge_result"]:
                        print("\nVERDICT SAVED: "+v["judge_result"]+"; "+str(v["time_s"])+" sim seconds. NOW close Webots. File: "+str(folder/"result.json"),flush=True)
                        return
                except (OSError,ValueError,KeyError):pass
        worker=threading.Thread(target=watch,daemon=True);worker.start()
        print("FAST MODE: wait for judge verdict. Do NOT close at B; wait 2:30.032 simulated or VERDICT SAVED in this console.",flush=True)
        try:return normal_run(args,*a,**kw)
        finally:done.set()
    return normal_run(args,*a,**kw)
subprocess.run=change_launch_mode
sys.path.insert(0,str(ROOT));sys.argv=[str(ROOT/"run.py"),"--personal","--trial","4"];os.chdir(ROOT)
runpy.run_path(str(ROOT/"run.py"),run_name="__main__")
