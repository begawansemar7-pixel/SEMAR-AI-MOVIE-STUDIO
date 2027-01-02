import json,os,tempfile,unittest,uuid,hashlib,time,threading
from pathlib import Path
import httpx
from fastapi.testclient import TestClient
from semar_engine.config import Config,DEV_USER
from semar_engine.runtime import runtime
from semar_engine.api import create_app
from semar_engine.worker import process_one
from semar_engine.planner import Hub,orchestrate
from semar_engine.store import SQLiteStore,SupabaseStore,Conflict
from semar_engine.render import probe

TOKEN="testing-local-token-0123456789"
def uid():return str(uuid.uuid4())
def body(title="Original Indonesian film"):
    return {"title":title,"brief":"A guardian protects a misty village and discovers courage.","duration_seconds":4,"ratio":"16:9","language":"Indonesian"}

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.cfg=Config(data_dir=Path(self.tmp.name),dev_token=TOKEN)
        self.store,self.storage=runtime(self.cfg)
        self.client=TestClient(create_app(self.cfg,self.store,self.storage));self.headers={"Authorization":"Bearer "+TOKEN}
    def tearDown(self):self.client.close();self.tmp.cleanup()
    def new_project(self,**overrides):
        r=self.client.post("/api/v1/projects",json={**body(),**overrides},headers=self.headers);self.assertEqual(r.status_code,201,r.text);return r.json()
    def plan(self,p):
        data={"request_key":uid(),"mode":"deterministic_local"}
        r=self.client.post(f"/api/v1/projects/{p['id']}/plans",json=data,headers=self.headers);self.assertEqual(r.status_code,202,r.text);j=r.json()
        dup=self.client.post(f"/api/v1/projects/{p['id']}/plans",json=data,headers=self.headers);self.assertEqual(dup.json()["id"],j["id"])
        self.assertEqual(process_one(self.cfg,self.store,self.storage),"succeeded")
        j=self.client.get(f"/api/v1/jobs/{j['id']}",headers=self.headers).json()
        self.assertEqual(j["result"]["plan"]["execution_mode"],"deterministic_local")
        return j
    def test_actual_end_to_end_render(self):
        p=self.new_project(duration_seconds=12);pid=p["id"]
        j=self.plan(p);plan=j["result"]["plan"];digest=j["result"]["digest"]
        a=self.client.post(f"/api/v1/projects/{pid}/demo-assets",headers=self.headers)
        self.assertEqual(a.status_code,201,a.text);assets=a.json()
        req={"request_key":uid(),"plan_job_id":j["id"],"digest":digest,"assets":{s["id"]:assets[i%len(assets)]["id"] for i,s in enumerate(plan["shots"])}}
        self.assertEqual(self.client.post(f"/api/v1/projects/{pid}/renders",headers=self.headers,json=req).status_code,409)
        self.assertEqual(self.client.post(f"/api/v1/projects/{pid}/approval",headers=self.headers,json={"plan_job_id":j["id"],"digest":"0"*64,"revision":0}).status_code,409)
        a=self.client.post(f"/api/v1/projects/{pid}/approval",headers=self.headers,json={"plan_job_id":j["id"],"digest":digest,"revision":0});self.assertEqual(a.status_code,200,a.text)
        self.assertEqual(self.client.post(f"/api/v1/projects/{pid}/approval",headers=self.headers,json={"plan_job_id":j["id"],"digest":digest,"revision":0}).status_code,409)
        r=self.client.post(f"/api/v1/projects/{pid}/renders",headers=self.headers,json=req);self.assertEqual(r.status_code,202,r.text);jobid=r.json()["id"]
        self.assertEqual(process_one(self.cfg,self.store,self.storage),"succeeded")
        out=self.client.get(f"/api/v1/jobs/{jobid}",headers=self.headers).json()
        self.assertEqual(out["status"],"succeeded",out);self.assertEqual(out["result"]["video_codec"],"h264")
        self.assertTrue(out["result"]["verified_decode"]);self.assertFalse(out["result"]["media_generated"])
        self.assertAlmostEqual(out["result"]["duration_seconds"],12,places=1)
        self.assertEqual(len(plan["shots"]),2)
        response=self.client.get(f"/api/v1/jobs/{jobid}/download",headers=self.headers);self.assertEqual(response.status_code,200,response.text if response.status_code!=200 else "")
        self.assertEqual(hashlib.sha256(response.content).hexdigest(),out["result"]["sha256"])
        sample=Path(os.environ.get("SEMAR_TEST_OUTPUT",str(Path(self.tmp.name)/"actual.mp4")));sample.parent.mkdir(parents=True,exist_ok=True);sample.write_bytes(response.content)
        video=next(s for s in probe(self.cfg,sample)["streams"] if s["codec_type"]=="video")
        self.assertEqual((video["width"],video["height"],video["avg_frame_rate"]),(1280,720,"24/1"))
        print("RENDER_PROOF",json.dumps({k:v for k,v in out["result"].items() if k!="object_key"}))
    def test_portrait_video_and_authorized_silent_audio(self):
        import wave,subprocess
        p=self.new_project(ratio="9:16");pid=p["id"];j=self.plan(p);digest=j["result"]["digest"]
        # Original color slate and a silent audio fixture: no external footage or music.
        clip=Path(self.tmp.name)/"slate.mp4"
        subprocess.run([self.cfg.ffmpeg,"-v","error","-y","-f","lavfi","-i","color=c=navy:s=320x240:r=24","-t","1","-c:v","libx264","-pix_fmt","yuv420p",str(clip)],check=True)
        audio=Path(self.tmp.name)/"silence.wav"
        with wave.open(str(audio),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b"\x00\x00"*16000)
        ids=[]
        for file,mime in [(clip,"video/mp4"),(audio,"audio/wav")]:
            r=self.client.post(f"/api/v1/projects/{pid}/assets",headers={**self.headers,"Content-Type":mime,"X-Rights-Confirmed":"true","X-Asset-Name":file.name},content=file.read_bytes())
            self.assertEqual(r.status_code,201,r.text);ids.append(r.json()["id"])
        r=self.client.post(f"/api/v1/projects/{pid}/approval",headers=self.headers,json={"plan_job_id":j["id"],"digest":digest,"revision":0})
        self.assertEqual(r.status_code,200,r.text)
        r=self.client.post(f"/api/v1/projects/{pid}/renders",headers=self.headers,json={"request_key":uid(),"plan_job_id":j["id"],"digest":digest,"assets":{"S01":ids[0]},"audio_id":ids[1]})
        self.assertEqual(r.status_code,202,r.text);jid=r.json()["id"]
        self.assertEqual(process_one(self.cfg,self.store,self.storage),"succeeded")
        out=self.client.get(f"/api/v1/jobs/{jid}",headers=self.headers).json()["result"]
        self.assertEqual((out["width"],out["height"],out["has_audio"]),(720,1280,True))
        self.assertAlmostEqual(out["duration_seconds"],4,places=1)
    def test_auth_upload_and_idempotency(self):
        self.assertEqual(self.client.get("/api/v1/projects").status_code,401)
        self.assertEqual(self.client.get("/api/v1/projects",headers={"Authorization":"Bearer incorrect"}).status_code,401)
        p=self.new_project();pid=p["id"];url=f"/api/v1/projects/{pid}/assets"
        self.assertEqual(self.client.post(url,headers={**self.headers,"Content-Type":"image/png"},content=b"not png").status_code,400)
        self.assertEqual(self.client.post(url,headers={**self.headers,"Content-Type":"image/png","X-Rights-Confirmed":"true"},content=b"not png").status_code,422)
        key=uid()
        self.assertEqual(self.client.post(f"/api/v1/projects/{pid}/plans",headers=self.headers,json={"request_key":key}).status_code,202)
        other=self.new_project()
        self.assertEqual(self.client.post(f"/api/v1/projects/{other['id']}/plans",headers=self.headers,json={"request_key":key}).status_code,409)
        self.assertEqual(self.client.post(f"/api/v1/projects/{pid}/plans",headers=self.headers,json={"request_key":uid(),"mode":"model_hub","approve_external":True,"max_cost_usd":1}).status_code,400)
    def test_lease_no_double_claim_and_expiry(self):
        p=self.new_project();j=self.store.enqueue(DEV_USER,p["id"],"plan",uid(),{"mode":"deterministic_local"})
        claimed=[]
        ts=[threading.Thread(target=lambda:claimed.append(self.store.claim(60))) for _ in range(4)]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertEqual(len([x for x in claimed if x]),1)
        with self.store.conn() as c:c.execute("UPDATE jobs SET lease_until=? WHERE id=?",(time.time()-1,j["id"]))
        self.assertIsNone(self.store.claim(60))
        self.assertEqual(self.store.get("jobs",DEV_USER,j["id"])["status"],"reconciliation")
        with self.assertRaises(Conflict):self.store.finish(next(x for x in claimed if x),"succeeded",{})
    def test_owner_isolation_supabase_auth_contract(self):
        # Network-free authentication contract test: user A and B have distinct server-verified IDs.
        a,b=uid(),uid()
        cfg=Config(mode="supabase",data_dir=Path(self.tmp.name),supabase_url="https://staging.example.invalid",supabase_publishable_key="test-publishable",supabase_service_key="test-server-only")
        def verify(req):
            val=req.headers["Authorization"]
            self.assertEqual(req.url.path,"/auth/v1/user")
            if val=="Bearer valid-a":return httpx.Response(200,json={"id":a,"is_anonymous":False})
            if val=="Bearer valid-b":return httpx.Response(200,json={"id":b,"is_anonymous":False})
            if val=="Bearer anonymous":return httpx.Response(200,json={"id":b,"is_anonymous":True})
            return httpx.Response(401)
        api=TestClient(create_app(cfg,self.store,self.storage,auth_client=httpx.Client(transport=httpx.MockTransport(verify))))
        h1={"Authorization":"Bearer valid-a"};h2={"Authorization":"Bearer valid-b"}
        p=api.post("/api/v1/projects",json=body(),headers=h1).json()
        self.assertEqual(api.get("/api/v1/projects",headers=h2).json(),[])
        self.assertEqual(api.get("/api/v1/projects/"+p["id"],headers=h2).status_code,404)
        self.assertEqual(api.get("/api/v1/projects",headers={"Authorization":"Bearer anonymous"}).status_code,403)
        api.close()
    def test_real_modelhub_adapter_bounded_contract(self):
        cfg=Config(data_dir=Path(self.tmp.name),dev_token=TOKEN,hub_enabled=True,hub_url="https://mock.example.invalid/v1",hub_key="test-only",hub_model="test-model",hub_max_run_cost_usd=.10)
        p=self.new_project();seen=[]
        messages=[
          {"logline":"A guardian learns courage","treatment":"Original temple story","character_lock":"Original guardian","visual_lock":"Teal and amber"},
          {"screenplay":"EXT. TEMPLE — DAY"},
          {"shots":[{"id":"S01","title":"Temple","duration_seconds":4,"camera":"Wide shot","description":"Guardian approaches the gate."}]}
        ]
        def provider(req):
            self.assertEqual(req.url.path,"/v1/chat/completions")
            self.assertEqual(req.headers["Authorization"],"Bearer test-only")
            data=json.loads(req.content);self.assertEqual(data["model"],"test-model");self.assertLessEqual(data["max_tokens"],1800);idx=len(seen);seen.append(data)
            return httpx.Response(200,json={"choices":[{"finish_reason":"stop","message":{"content":json.dumps(messages[idx])}}],"usage":{"total_tokens":100}})
        hub=Hub(cfg,httpx.Client(transport=httpx.MockTransport(provider)))
        stages=[];out=orchestrate(p,"model_hub",hub,stages.append)
        self.assertEqual(len(seen),3);self.assertEqual(stages,["director","screenwriter","storyboard","continuity_qa"])
        self.assertEqual(out["plan"]["execution_mode"],"model_hub");self.assertEqual(len(out["plan"]["provenance"]),3)
    def test_supabase_rest_owner_filter(self):
        cfg=Config(mode="supabase",data_dir=Path(self.tmp.name),supabase_url="https://staging.example.invalid",supabase_publishable_key="test-publishable",supabase_service_key="test-server-only")
        owner,project=uid(),uid()
        def transport(req):
            self.assertEqual(req.url.path,"/rest/v1/semar_v21_projects")
            self.assertEqual(req.url.params["owner_id"],"eq."+owner)
            self.assertEqual(req.url.params["id"],"eq."+project)
            self.assertEqual(req.headers["apikey"],"test-server-only")
            return httpx.Response(200,json=[])
        self.assertIsNone(SupabaseStore(cfg,httpx.Client(transport=httpx.MockTransport(transport))).get("projects",owner,project))

if __name__=="__main__":unittest.main()
