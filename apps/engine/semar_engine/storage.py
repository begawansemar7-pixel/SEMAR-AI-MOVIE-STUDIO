import re
from pathlib import Path
import httpx
from urllib.parse import quote

def safe_key(key):
    if not re.fullmatch(r"[0-9a-f-]{36}/[0-9a-f-]{36}/[0-9a-f-]{36}\.(png|jpg|webp|mp4|wav|mp3|m4a)",key):raise ValueError("Invalid object key")
    return key

class LocalStorage:
    def __init__(self,root):self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
    def put(self,key,data,mime):
        path=self.root/safe_key(key);path.parent.mkdir(parents=True,exist_ok=True)
        # Exclusive write: no accidental overwrite of immutable assets.
        with path.open("xb") as f:f.write(data)
    def get(self,key,max_bytes):
        p=self.root/safe_key(key)
        if not p.is_file() or p.stat().st_size>max_bytes:raise ValueError("Media is missing or exceeds permitted size")
        return p.read_bytes()
    def delete(self,key):
        (self.root/safe_key(key)).unlink(missing_ok=True)

class SupabaseStorage:
    def __init__(self,cfg,client=None):
        self.base=cfg.supabase_url+"/storage/v1/object/"+quote(cfg.supabase_bucket,safe="")
        self.headers={"apikey":cfg.supabase_service_key,"Authorization":"Bearer "+cfg.supabase_service_key}
        self.client=client or httpx.Client(timeout=60,follow_redirects=False,trust_env=False)
    def put(self,key,data,mime):
        r=self.client.post(self.base+"/"+quote(safe_key(key),safe="/"),headers={**self.headers,"Content-Type":mime,"x-upsert":"false"},content=data)
        if not r.is_success:raise RuntimeError("Object storage upload failed")
    def get(self,key,max_bytes):
        endpoint=self.base.replace("/object/","/object/authenticated/")+"/"+quote(safe_key(key),safe="/")
        with self.client.stream("GET",endpoint,headers=self.headers) as r:
            if not r.is_success:raise RuntimeError("Object storage download failed")
            out=bytearray()
            for b in r.iter_bytes():
                out.extend(b)
                if len(out)>max_bytes:raise ValueError("Media exceeds permitted size")
            return bytes(out)
    def delete(self,key):
        # Private bucket delete via Storage API; no bulk/path wildcard.
        r=self.client.request("DELETE",self.base,headers={**self.headers,"Content-Type":"application/json"},json={"prefixes":[safe_key(key)]})
        if not r.is_success:raise RuntimeError("Object storage cleanup failed")
