"""Smoke test with real HTTP API and a separate worker process, isolated temporary data."""
import os,sys,tempfile,subprocess,time,secrets,uuid,hashlib
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="semar-http-") as temp:
    tok=secrets.token_urlsafe(32)
    env={**os.environ,"PYTHONPATH":str(ROOT/"apps/engine"),"SEMAR_MODE":"local","SEMAR_DEV_TOKEN":tok,"SEMAR_DATA_DIR":temp,"MODEL_HUB_ENABLE_EXTERNAL":"0"}
    port=18742;base=f"http://127.0.0.1:{port}"
    api=subprocess.Popen([sys.executable,"-m","uvicorn","semar_engine.api:create_app","--factory","--host","127.0.0.1","--port",str(port)],env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    worker=subprocess.Popen([sys.executable,"-m","semar_engine.worker"],env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=base,headers={"Authorization":"Bearer "+tok},trust_env=False,timeout=15) as client:
            for i in range(50):
                try:
                    if client.get("/api/v1/health").status_code==200:break
                except httpx.HTTPError:pass
                time.sleep(.2)
            else:raise RuntimeError("API startup failed")
            assert "Autonomous Film Production Engine" in client.get("/engine.html").text
            assert client.get("/engine.js").status_code==200
            def req(method,path,**kwargs):
                r=client.request(method,"/api/v1"+path,**kwargs);r.raise_for_status();return r.json()
            def key():return str(uuid.uuid4())
            def wait(j):
                for _ in range(80):
                    out=req("GET","/jobs/"+j["id"])
                    if out["status"]=="succeeded":return out
                    if out["status"] in ("failed","reconciliation","cancelled"):raise RuntimeError(out["status"]+" "+str(out["error"]))
                    time.sleep(.5)
                raise TimeoutError("Worker job timeout")
            p=req("POST","/projects",json={"title":"Original HTTP smoke test","brief":"A guardian finds courage in the mist.","duration_seconds":3,"ratio":"16:9"})
            path="/projects/"+p["id"]
            plan=wait(req("POST",path+"/plans",json={"request_key":key()}))
            digest=plan["result"]["digest"]
            req("POST",path+"/approval",json={"plan_job_id":plan["id"],"digest":digest,"revision":0})
            assets=req("POST",path+"/demo-assets")
            render=wait(req("POST",path+"/renders",json={"request_key":key(),"plan_job_id":plan["id"],"digest":digest,"assets":{"S01":assets[0]["id"]}}))
            file=client.get("/api/v1/jobs/"+render["id"]+"/download");file.raise_for_status()
            assert render["result"]["verified_decode"] and hashlib.sha256(file.content).hexdigest()==render["result"]["sha256"]
        print("PASS: live HTTP API, static console, separate queue worker, approval, real MP4 download, checksum.")
    finally:
        for proc in (worker,api):
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
