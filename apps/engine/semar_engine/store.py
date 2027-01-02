"""Storage interface and two implementations. Only the worker receives unscoped queue access."""
from __future__ import annotations
import sqlite3, json, uuid, time
from datetime import datetime, timezone
from pathlib import Path
import httpx

def newid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc).isoformat()
def canonical(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)
class Conflict(Exception): pass
class NotFound(Exception): pass

class SQLiteStore:
    def __init__(self, path:Path):
        self.path=path
        with self.conn() as c:
            c.executescript("""
             PRAGMA journal_mode=WAL;
             CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,title TEXT NOT NULL,brief TEXT NOT NULL,duration_seconds INTEGER NOT NULL,ratio TEXT NOT NULL,language TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 0,approved_job_id TEXT,approved_digest TEXT,created_at TEXT NOT NULL);
             CREATE INDEX IF NOT EXISTS project_owner ON projects(owner_id,created_at);
             CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,project_id TEXT NOT NULL,kind TEXT NOT NULL,name TEXT NOT NULL,object_key TEXT NOT NULL,sha256 TEXT NOT NULL,bytes INTEGER NOT NULL,mime TEXT NOT NULL,rights_basis TEXT NOT NULL,metadata TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(project_id) REFERENCES projects(id));
             CREATE INDEX IF NOT EXISTS asset_owner ON assets(owner_id,project_id);
             CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,project_id TEXT NOT NULL,kind TEXT NOT NULL,request_key TEXT NOT NULL,spec TEXT NOT NULL,status TEXT NOT NULL,stage TEXT NOT NULL,result TEXT,error TEXT,lease_token TEXT,lease_until REAL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(owner_id,request_key),FOREIGN KEY(project_id) REFERENCES projects(id));
             CREATE INDEX IF NOT EXISTS queue_jobs ON jobs(status,created_at);
             CREATE INDEX IF NOT EXISTS job_owner ON jobs(owner_id,project_id,created_at);
            """)
    def conn(self):
        c=sqlite3.connect(self.path,timeout=20)
        c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
        return c
    @staticmethod
    def decode(row):
        if row is None:return None
        d=dict(row)
        for k in ("metadata","spec","result"):
            if k in d and d[k] is not None:d[k]=json.loads(d[k])
        return d
    def insert(self,table,d):
        # Table identifiers are internal constants, never supplied by API callers.
        fields=list(d)
        vals=[canonical(d[k]) if k in ("metadata","spec","result") and d[k] is not None else d[k] for k in fields]
        with self.conn() as c:c.execute(f"INSERT INTO {table}({','.join(fields)}) VALUES({','.join('?' for _ in fields)})",vals)
        return d
    def get(self,table,owner,id):
        with self.conn() as c:return self.decode(c.execute(f"SELECT * FROM {table} WHERE owner_id=? AND id=?",(owner,id)).fetchone())
    def list(self,table,owner,project_id=None):
        with self.conn() as c:
            where="owner_id=?";args=[owner]
            if project_id:where+=" AND project_id=?";args.append(project_id)
            return [self.decode(r) for r in c.execute(f"SELECT * FROM {table} WHERE {where} ORDER BY created_at DESC LIMIT 100",args)]
    def create_project(self,owner,fields):
        return self.insert("projects",dict(id=newid(),owner_id=owner,revision=0,approved_job_id=None,approved_digest=None,created_at=now(),**fields))
    def add_asset(self,row):return self.insert("assets",row)
    def approve(self,owner,id,rev,job_id,digest):
        with self.conn() as c:
            n=c.execute("UPDATE projects SET approved_job_id=?,approved_digest=?,revision=revision+1 WHERE id=? AND owner_id=? AND revision=?",(job_id,digest,id,owner,rev)).rowcount
            if not n:raise Conflict("Project revision changed; reload.")
        return self.get("projects",owner,id)
    def enqueue(self,owner,project_id,kind,key,spec):
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            old=self.decode(c.execute("SELECT * FROM jobs WHERE owner_id=? AND request_key=?",(owner,key)).fetchone())
            if old:
                if old["kind"]!=kind or old["project_id"]!=project_id or canonical(old["spec"])!=canonical(spec):raise Conflict("Idempotency key belongs to a different request")
                return old
            d=dict(id=newid(),owner_id=owner,project_id=project_id,kind=kind,request_key=key,spec=spec,status="queued",stage="queued",result=None,error=None,lease_token=None,lease_until=None,created_at=now(),updated_at=now())
            cols=list(d); c.execute(f"INSERT INTO jobs({','.join(cols)}) VALUES({','.join('?' for _ in cols)})",[canonical(d[k]) if k=="spec" else d[k] for k in cols])
            return d
    def claim(self,seconds):
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE jobs SET status='reconciliation',stage='lease_expired',updated_at=? WHERE status='running' AND lease_until<?",(now(),time.time()))
            r=c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created_at,id LIMIT 1").fetchone()
            if not r:return None
            token=newid();lease=time.time()+seconds
            c.execute("UPDATE jobs SET status='running',stage='claimed',lease_token=?,lease_until=?,updated_at=? WHERE id=?",(token,lease,now(),r["id"]))
            result=self.decode(r);result.update(status="running",stage="claimed",lease_token=token,lease_until=lease)
            return result
    def progress(self,job,stage):
        with self.conn() as c:
            if not c.execute("UPDATE jobs SET stage=?,updated_at=? WHERE id=? AND lease_token=? AND status='running' AND lease_until>=?",(stage,now(),job["id"],job["lease_token"],time.time())).rowcount:raise Conflict("Worker lease lost")
    def finish(self,job,status,result=None,error=None):
        with self.conn() as c:
            n=c.execute("UPDATE jobs SET status=?,stage=?,result=?,error=?,updated_at=?,lease_token=NULL,lease_until=NULL WHERE id=? AND lease_token=? AND status='running' AND lease_until>=?",(status,status,canonical(result) if result is not None else None,error,now(),job["id"],job["lease_token"],time.time())).rowcount
            if not n:raise Conflict("Worker lease lost")
    def cancel(self,owner,id):
        with self.conn() as c:
            n=c.execute("UPDATE jobs SET status='cancelled',stage='cancelled',updated_at=? WHERE id=? AND owner_id=? AND status='queued'",(now(),id,owner)).rowcount
            if not n:raise Conflict("Only queued jobs may be cancelled")
        return self.get("jobs",owner,id)

class SupabaseStore:
    """Server-only Data API adapter. Owner predicates are mandatory on public-facing methods.
    The database additionally revokes anon/authenticated mutation privileges.
    """
    def __init__(self,cfg,client=None):
        self.base=cfg.supabase_url+"/rest/v1"
        self.headers={"apikey":cfg.supabase_service_key,"Authorization":"Bearer "+cfg.supabase_service_key,"Prefer":"return=representation"}
        self.client=client or httpx.Client(timeout=25,follow_redirects=False,trust_env=False)
    def req(self,method,path,params=None,data=None,allow_conflict=False):
        try:r=self.client.request(method,self.base+"/"+path,headers=self.headers,params=params,json=data)
        except httpx.HTTPError as e:raise RuntimeError("Supabase Data API unavailable") from e
        if allow_conflict and r.status_code==409:return None
        if not r.is_success:raise RuntimeError("Supabase Data API rejected the operation")
        return r.json() if r.content else []
    def get(self,table,owner,id):
        rows=self.req("GET","semar_v21_"+table,{"owner_id":"eq."+owner,"id":"eq."+id,"select":"*","limit":"1"})
        return rows[0] if rows else None
    def list(self,table,owner,project_id=None):
        q={"owner_id":"eq."+owner,"select":"*","order":"created_at.desc","limit":"100"}
        if project_id:q["project_id"]="eq."+project_id
        return self.req("GET","semar_v21_"+table,q)
    def create_project(self,owner,fields):
        return self.req("POST","semar_v21_projects",data={"id":newid(),"owner_id":owner,**fields})[0]
    def add_asset(self,row):return self.req("POST","semar_v21_assets",data=row)[0]
    def approve(self,owner,id,rev,job_id,digest):
        rows=self.req("PATCH","semar_v21_projects",{"owner_id":"eq."+owner,"id":"eq."+id,"revision":"eq."+str(rev)},{"approved_job_id":job_id,"approved_digest":digest,"revision":rev+1})
        if not rows:raise Conflict("Project revision changed; reload.")
        return rows[0]
    def enqueue(self,owner,project_id,kind,key,spec):
        row={"id":newid(),"owner_id":owner,"project_id":project_id,"kind":kind,"request_key":key,"spec":spec,"status":"queued","stage":"queued"}
        out=self.req("POST","semar_v21_jobs",data=row,allow_conflict=True)
        if out:return out[0]
        old=self.req("GET","semar_v21_jobs",{"owner_id":"eq."+owner,"request_key":"eq."+key,"select":"*","limit":"1"})
        if old and old[0]["kind"]==kind and old[0]["project_id"]==project_id and canonical(old[0]["spec"])==canonical(spec):return old[0]
        raise Conflict("Idempotency key belongs to a different request")
    def claim(self,seconds):
        rows=self.req("POST","rpc/semar_v21_claim",data={"p_lease_seconds":seconds})
        return rows[0] if rows else None
    def progress(self,job,stage):
        rows=self.req("PATCH","semar_v21_jobs",{"id":"eq."+job["id"],"status":"eq.running","lease_token":"eq."+job["lease_token"],"lease_until":"gte."+str(time.time())},{"stage":stage,"updated_at":now()})
        if not rows:raise Conflict("Worker lease lost")
    def finish(self,job,status,result=None,error=None):
        rows=self.req("PATCH","semar_v21_jobs",{"id":"eq."+job["id"],"status":"eq.running","lease_token":"eq."+job["lease_token"],"lease_until":"gte."+str(time.time())},{"status":status,"stage":status,"result":result,"error":error,"lease_token":None,"lease_until":None,"updated_at":now()})
        if not rows:raise Conflict("Worker lease lost")
    def cancel(self,owner,id):
        rows=self.req("PATCH","semar_v21_jobs",{"owner_id":"eq."+owner,"id":"eq."+id,"status":"eq.queued"},{"status":"cancelled","stage":"cancelled","updated_at":now()})
        if not rows:raise Conflict("Only queued jobs may be cancelled")
        return rows[0]
