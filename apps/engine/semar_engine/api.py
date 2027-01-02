import secrets,hashlib,tempfile,uuid,re
from pathlib import Path
from typing import Literal,Annotated
import httpx
from fastapi import FastAPI,Depends,HTTPException,Header,Request
from fastapi.responses import Response,JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field,ConfigDict
from .config import Config,DEV_USER
from .runtime import runtime
from .store import Conflict,newid,now
from .planner import plan_digest
from .render import validate_input

class Strict(BaseModel):model_config=ConfigDict(extra="forbid")
class ProjectIn(Strict):
    title:str=Field(min_length=1,max_length=120)
    brief:str=Field(min_length=3,max_length=3000)
    duration_seconds:int=Field(ge=1,le=90)
    ratio:Literal["16:9","9:16"]="16:9"
    language:str=Field(default="Indonesian",min_length=1,max_length=40)
class PlanIn(Strict):
    request_key:uuid.UUID
    mode:Literal["deterministic_local","model_hub"]="deterministic_local"
    approve_external:bool=False
    max_cost_usd:float=Field(default=0,ge=0,le=1000,allow_inf_nan=False)
class ApprovalIn(Strict):
    plan_job_id:uuid.UUID
    digest:str=Field(pattern=r"^[0-9a-f]{64}$")
    revision:int=Field(ge=0)
class RenderIn(Strict):
    request_key:uuid.UUID
    plan_job_id:uuid.UUID
    digest:str=Field(pattern=r"^[0-9a-f]{64}$")
    assets:dict[str,uuid.UUID]
    audio_id:uuid.UUID|None=None

MIMES={"image/png":("image","png"),"image/jpeg":("image","jpg"),"image/webp":("image","webp"),"video/mp4":("video","mp4"),"audio/wav":("audio","wav"),"audio/x-wav":("audio","wav"),"audio/mpeg":("audio","mp3"),"audio/mp4":("audio","m4a"),"audio/x-m4a":("audio","m4a")}

def create_app(cfg:Config|None=None,store=None,storage=None,auth_client=None):
    cfg=cfg or Config.from_env()
    cfg.validate()
    if store is None or storage is None:store,storage=runtime(cfg)
    app=FastAPI(title="SEMAR AI Movie Studio 2.1",version="2.1.0",docs_url="/api/docs",openapi_url="/api/openapi.json")
    app.state.config=cfg;app.state.store=store;app.state.storage=storage
    auth_client=auth_client or httpx.Client(timeout=10,follow_redirects=False,trust_env=False)
    @app.exception_handler(Conflict)
    async def handle_conflict(req,e):return JSONResponse({"detail":str(e)},status_code=409)
    @app.middleware("http")
    async def secure_headers(request,call_next):
        response=await call_next(request);response.headers["X-Content-Type-Options"]="nosniff";response.headers["Referrer-Policy"]="no-referrer";response.headers["X-Frame-Options"]="DENY"
        if request.url.path.startswith("/api/"):response.headers["Cache-Control"]="no-store"
        return response
    def auth(authorization:Annotated[str|None,Header()]=None):
        if not authorization or not authorization.startswith("Bearer "):raise HTTPException(401,"Bearer authentication required")
        token=authorization[7:]
        if len(token)>8192:raise HTTPException(401,"Invalid token")
        if cfg.mode=="local":
            if not secrets.compare_digest(token,cfg.dev_token):raise HTTPException(401,"Invalid development token")
            return DEV_USER
        try:
            r=auth_client.get(cfg.supabase_url+"/auth/v1/user",headers={"apikey":cfg.supabase_publishable_key,"Authorization":"Bearer "+token})
            if not r.is_success:raise HTTPException(401,"Invalid Supabase session")
            d=r.json()
            if d.get("is_anonymous") is True:raise HTTPException(403,"Anonymous accounts are not allowed")
            return str(uuid.UUID(d["id"]))
        except HTTPException:raise
        except (ValueError,KeyError):raise HTTPException(401,"Invalid Supabase identity")
        except httpx.HTTPError:raise HTTPException(503,"Authentication provider unavailable")
    def owned(table,owner,id,project_id=None):
        row=store.get(table,owner,str(id))
        if not row or (project_id is not None and row.get("project_id")!=str(project_id)):raise HTTPException(404,"Resource not found")
        return row
    def output_job(row):
        out={k:v for k,v in row.items() if k not in ("lease_token","lease_until","owner_id")}
        if isinstance(out.get("result"),dict):out["result"]={k:v for k,v in out["result"].items() if k!="object_key"}
        return out
    def output_asset(row):
        return {k:v for k,v in row.items() if k not in ("object_key","owner_id")}
    @app.get("/api/v1/health")
    def health():return {"status":"ok","version":"2.1.0","persistence":cfg.mode,"model_hub_enabled":cfg.hub_enabled,"render_engine":"FFmpeg","note":"worker must be run separately"}
    @app.get("/api/v1/session")
    def session(owner=Depends(auth)):return {"authenticated":True,"mode":cfg.mode,"model_hub_enabled":cfg.hub_enabled,"model_hub_estimated_ceiling_usd":cfg.hub_max_run_cost_usd if cfg.hub_enabled else None}
    @app.post("/api/v1/projects",status_code=201)
    def create_project(body:ProjectIn,owner=Depends(auth)):return store.create_project(owner,body.model_dump())
    @app.get("/api/v1/projects")
    def projects(owner=Depends(auth)):return store.list("projects",owner)
    @app.get("/api/v1/projects/{pid}")
    def project(pid:uuid.UUID,owner=Depends(auth)):return owned("projects",owner,pid)
    @app.post("/api/v1/projects/{pid}/plans",status_code=202)
    def queue_plan(pid:uuid.UUID,body:PlanIn,owner=Depends(auth)):
        p=owned("projects",owner,pid)
        if body.mode=="model_hub" and (not cfg.hub_enabled or not body.approve_external or body.max_cost_usd<cfg.hub_max_run_cost_usd):
            raise HTTPException(400,"Model Hub not enabled or explicit estimated-cost approval is insufficient")
        snapshot={k:p[k] for k in ("id","title","brief","duration_seconds","ratio","language")}
        spec={**body.model_dump(mode="json",exclude={"request_key"}),"project":snapshot}
        return output_job(store.enqueue(owner,str(pid),"plan",str(body.request_key),spec))
    @app.post("/api/v1/projects/{pid}/approval")
    def approve(pid:uuid.UUID,body:ApprovalIn,owner=Depends(auth)):
        p=owned("projects",owner,pid);j=owned("jobs",owner,body.plan_job_id,pid)
        if j["kind"]!="plan" or j["status"]!="succeeded" or not j.get("result") or j["result"]["digest"]!=body.digest or plan_digest(j["result"]["plan"])!=body.digest:
            raise HTTPException(409,"Approve an exact successful plan")
        return store.approve(owner,str(pid),body.revision,str(body.plan_job_id),body.digest)
    def register_asset(owner,pid,name,mime,data,rights):
        kind,ext=MIMES[mime];id=newid();key=f"{owner}/{pid}/{id}.{ext}"
        with tempfile.TemporaryDirectory(prefix="semar-upload-") as temp:
            path=Path(temp)/("input."+ext);path.write_bytes(data)
            try:meta=validate_input(cfg,path,kind)
            except (RuntimeError,ValueError,KeyError,TypeError):raise HTTPException(422,"File is not a supported valid media input")
        row={"id":id,"owner_id":owner,"project_id":pid,"kind":kind,"name":name[:120],"object_key":key,"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data),"mime":mime,"rights_basis":rights,"metadata":meta,"created_at":now()}
        storage.put(key,data,mime)
        try:return output_asset(store.add_asset(row))
        except Exception:
            try:storage.delete(key)
            except Exception:pass
            raise
    @app.post("/api/v1/projects/{pid}/assets",status_code=201)
    async def upload(pid:uuid.UUID,request:Request,owner=Depends(auth),x_asset_name:Annotated[str|None,Header()]=None,x_rights_confirmed:Annotated[str|None,Header()]=None):
        owned("projects",owner,pid)
        if x_rights_confirmed!="true":raise HTTPException(400,"Confirm ownership or authorization for this file")
        mime=request.headers.get("content-type","").split(";")[0]
        if mime not in MIMES:raise HTTPException(415,"Unsupported content type")
        buf=bytearray()
        async for b in request.stream():
            buf.extend(b)
            if len(buf)>cfg.max_upload:raise HTTPException(413,"Upload exceeds 25 MiB limit")
        if not buf:raise HTTPException(400,"Empty upload")
        return register_asset(owner,str(pid),x_asset_name or "Authorized media",mime,bytes(buf),"user_attested_authorized")
    @app.post("/api/v1/projects/{pid}/demo-assets",status_code=201)
    def demo_assets(pid:uuid.UUID,owner=Depends(auth)):
        owned("projects",owner,pid)
        result=[]
        for path in ("temple.webp","noir.webp"):
            f=cfg.web_dir/"assets"/path
            if not f.is_file():raise HTTPException(404,"Demo asset unavailable")
            result.append(register_asset(owner,str(pid),f"Original demo {path}","image/webp",f.read_bytes(),"original_demo_concept"))
        return result
    @app.get("/api/v1/projects/{pid}/assets")
    def assets(pid:uuid.UUID,owner=Depends(auth)):
        owned("projects",owner,pid);return [output_asset(r) for r in store.list("assets",owner,str(pid))]
    @app.post("/api/v1/projects/{pid}/renders",status_code=202)
    def queue_render(pid:uuid.UUID,body:RenderIn,owner=Depends(auth)):
        p=owned("projects",owner,pid);j=owned("jobs",owner,body.plan_job_id,pid)
        if p["approved_job_id"]!=str(body.plan_job_id) or p["approved_digest"]!=body.digest or j["status"]!="succeeded" or j["kind"]!="plan" or not j.get("result") or plan_digest(j["result"]["plan"])!=body.digest:raise HTTPException(409,"Exact plan must be approved first")
        if set(body.assets)!=set(s["id"] for s in j["result"]["plan"]["shots"]):raise HTTPException(422,"Specify exactly one authorized visual asset for each shot")
        for aid in body.assets.values():
            a=owned("assets",owner,aid,pid)
            if a["kind"] not in ("image","video") or not a["rights_basis"]:raise HTTPException(422,"Invalid visual asset")
        if body.audio_id:
            a=owned("assets",owner,body.audio_id,pid)
            if a["kind"]!="audio" or not a["rights_basis"]:raise HTTPException(422,"Invalid audio asset")
        spec=body.model_dump(mode="json",exclude={"request_key"})
        return output_job(store.enqueue(owner,str(pid),"render",str(body.request_key),spec))
    @app.get("/api/v1/projects/{pid}/jobs")
    def jobs(pid:uuid.UUID,owner=Depends(auth)):
        owned("projects",owner,pid);return [output_job(r) for r in store.list("jobs",owner,str(pid))]
    @app.get("/api/v1/jobs/{jid}")
    def job(jid:uuid.UUID,owner=Depends(auth)):return output_job(owned("jobs",owner,jid))
    @app.post("/api/v1/jobs/{jid}/cancel")
    def cancel(jid:uuid.UUID,owner=Depends(auth)):
        owned("jobs",owner,jid);return output_job(store.cancel(owner,str(jid)))
    @app.get("/api/v1/jobs/{jid}/download")
    def download(jid:uuid.UUID,owner=Depends(auth)):
        j=owned("jobs",owner,jid)
        if j["kind"]!="render" or j["status"]!="succeeded" or not j.get("result") or not j["result"].get("verified_decode"):raise HTTPException(409,"No verified render output")
        r=j["result"];data=storage.get(r["object_key"],cfg.max_output_bytes)
        if hashlib.sha256(data).hexdigest()!=r["sha256"]:raise HTTPException(409,"Render checksum mismatch")
        return Response(data,media_type="video/mp4",headers={"Content-Disposition":f'attachment; filename="semar-{jid}.mp4"'})
    if cfg.web_dir.is_dir():app.mount("/",StaticFiles(directory=cfg.web_dir,html=True),name="studio")
    return app

def main():
    import uvicorn
    cfg=Config.from_env();uvicorn.run(create_app(cfg),host="127.0.0.1" if cfg.mode=="local" else "0.0.0.0",port=8080)
if __name__=="__main__":main()
