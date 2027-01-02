import time,argparse,logging
from .config import Config
from .runtime import runtime
from .store import Conflict,newid
from .planner import orchestrate,Hub,plan_digest
from .render import render_movie

def process_one(cfg,store,storage,hub=None):
    job=store.claim(cfg.lease_seconds)
    if not job:return None
    owner=job["owner_id"];pid=job["project_id"];spec=job["spec"];out_key=None
    try:
        p=store.get("projects",owner,pid)
        if not p:raise ValueError("Owned project not found")
        def progress(stage):store.progress(job,stage)
        if job["kind"]=="plan":
            mode=spec["mode"]
            if mode=="model_hub":
                if not cfg.hub_enabled or not spec["approve_external"] or spec["max_cost_usd"]<cfg.hub_max_run_cost_usd:raise ValueError("Model Hub execution is not authorized under current configuration")
            result=orchestrate(spec["project"],mode,hub or Hub(cfg),progress)
        elif job["kind"]=="render":
            if p["approved_digest"]!=spec["digest"] or p["approved_job_id"]!=spec["plan_job_id"]:raise ValueError("Approval has changed; queue a new render")
            approved=store.get("jobs",owner,spec["plan_job_id"])
            if not approved or approved["project_id"]!=pid or approved["status"]!="succeeded" or approved["kind"]!="plan":raise ValueError("Approved plan is missing")
            plan=approved["result"]["plan"]
            if plan_digest(plan)!=spec["digest"]:raise ValueError("Approved plan checksum mismatch")
            owned_assets={}
            for sid,aid in spec["assets"].items():
                a=store.get("assets",owner,aid)
                if not a or a["project_id"]!=pid or a["kind"] not in ("image","video") or not a["rights_basis"]:raise ValueError("Required authorized visual asset is missing")
                owned_assets[sid]=a
            if set(owned_assets)!=set(x["id"] for x in plan["shots"]):raise ValueError("Shot-to-asset mapping incomplete")
            audio=None
            if spec.get("audio_id"):
                audio=store.get("assets",owner,spec["audio_id"])
                if not audio or audio["project_id"]!=pid or audio["kind"]!="audio" or not audio["rights_basis"]:raise ValueError("Authorized audio asset missing")
            b,meta=render_movie(cfg,plan,owned_assets,audio,storage,progress)
            # Check the approval again before committing an output. Never publish unapproved output.
            current=store.get("projects",owner,pid)
            if current["approved_digest"]!=spec["digest"] or current["approved_job_id"]!=spec["plan_job_id"]:raise ValueError("Approval changed during rendering")
            progress("store_verified_output")
            out_key=f"{owner}/{pid}/{newid()}.mp4";storage.put(out_key,b,"video/mp4")
            result={**meta,"object_key":out_key,"plan_digest":spec["digest"],"media_generated":False,"rendered":True,"note":"Actual FFmpeg assembly from authorized inputs; not AI-generated video."}
        else:raise ValueError("Unsupported job")
        store.finish(job,"succeeded",result=result)
        return "succeeded"
    except Conflict:
        if out_key:
            try:storage.delete(out_key)
            except Exception:pass
        return "reconciliation"
    except Exception as e:
        # Do not include provider response bodies, credentials, or user text in errors.
        msg=str(e) if isinstance(e,(ValueError,RuntimeError)) and len(str(e))<=200 else "Worker failed validation or execution; review job"
        final_state="reconciliation" if job["kind"]=="plan" and spec.get("mode")=="model_hub" else "failed"
        if out_key:
            try:storage.delete(out_key)
            except Exception:pass
        try:store.finish(job,final_state,error=msg)
        except Conflict:pass
        return final_state

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--once",action="store_true");args=parser.parse_args()
    cfg=Config.from_env();store,storage=runtime(cfg)
    if args.once:
        status=process_one(cfg,store,storage);print(status or "queue empty");return
    print("SEMAR worker ready; no automatic retry of uncertain jobs",flush=True)
    while True:
        try:
            status=process_one(cfg,store,storage)
            if status:print("Job outcome:",status,flush=True)
            else:time.sleep(1.5)
        except KeyboardInterrupt:break
        except Exception:logging.error("Worker store unavailable; waiting before polling");time.sleep(5)
if __name__=="__main__":main()
