'use strict';
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state={token:'',session:null,projects:[],project:null,assets:[],jobs:[],plan:null,busy:false,videoUrl:null,version:0};
const root='/api/v1';
const path=()=>'/projects/'+state.project.id;
function message(text='',error=false){$('message').textContent=text;$('message').classList.toggle('error',error)}
async function api(url,{method='GET',json,body,headers={},raw=false}={}){
  const h={...headers};if(state.token)h.Authorization='Bearer '+state.token;
  if(json!==undefined){h['Content-Type']='application/json';body=JSON.stringify(json);}
  const res=await fetch(root+url,{method,headers:h,body,cache:'no-store',redirect:'error'});
  if(!res.ok){let d;try{d=(await res.json()).detail}catch{};throw Error(typeof d==='string'?d:'Request failed: '+res.status)}
  return raw?res.blob():res.json();
}
const uid=()=>crypto.randomUUID();
async function work(fn){if(state.busy)return;state.busy=true;try{message();await fn()}catch(e){message(e.message||'Request failed.',true)}finally{state.busy=false}}
function clearVideo(){if(state.videoUrl)URL.revokeObjectURL(state.videoUrl);state.videoUrl=null;$('video').pause();$('video').removeAttribute('src');$('video').hidden=true}
function disconnect(){
  if(state.busy)return;
  state.version++;state.token='';state.session=null;state.project=null;state.assets=[];state.jobs=[];state.plan=null;
  $('token').value='';$('token').disabled=false;$('connectButton').disabled=false;$('workspace').hidden=true;$('disconnect').disabled=true;$('connectionDot').classList.remove('online');$('connectionLabel').textContent='Engine not connected';clearVideo();message('Disconnected.');
}
async function loadHealth(){try{const h=await api('/health');$('healthBadge').textContent='API online · '+h.persistence;$('healthInfo').textContent='FFmpeg engine · Model Hub '+(h.model_hub_enabled?'enabled':'disabled')+'. Start the separate worker to process jobs.'}catch{$('healthBadge').textContent='Backend offline';$('healthInfo').textContent='Open this page from the SEMAR API server (localhost:8080/engine.html). This standalone static site cannot run the engine.'}}
$('connectForm').addEventListener('submit',e=>{e.preventDefault();work(async()=>{
  state.token=$('token').value.trim();
  try{state.session=await api('/session')}catch(err){state.token='';throw err}
  $('token').value='';$('token').disabled=true;$('connectButton').disabled=true;$('workspace').hidden=false;$('disconnect').disabled=false;$('connectionDot').classList.add('online');
  $('connectionLabel').textContent='Connected · '+state.session.mode;
  $('mode').options[1].disabled=!state.session.model_hub_enabled;$('mode').value='deterministic_local';$('hubConsent').hidden=true;
  $('hubCost').textContent='Operator-estimated ceiling: $'+(state.session.model_hub_estimated_ceiling_usd??0)+' per planning run; actual provider billing may differ.';
  $('budget').value=state.session.model_hub_estimated_ceiling_usd??0;
  await loadProjects();message('Engine connected.');
})});
$('disconnect').onclick=disconnect;
$('mode').onchange=()=>$('hubConsent').hidden=$('mode').value!=='model_hub';
async function loadProjects(preferred){
  const version=state.version;const ps=await api('/projects');if(version!==state.version)return;
  state.projects=ps;
  const old=preferred||state.project?.id;
  $('projectSelect').innerHTML='<option value="">Select a project</option>'+ps.map(p=>'<option value="'+esc(p.id)+'">'+esc(p.title)+'</option>').join('');
  const id=ps.some(p=>p.id===old)?old:ps[0]?.id;
  $('projectSelect').value=id||'';
  if(state.project?.id!==id){state.project=ps.find(p=>p.id===id)||null;state.version++;state.plan=null;state.assets=[];state.jobs=[];clearVideo()}
  await refresh();draw();
}
$('projectSelect').onchange=()=>work(async()=>{state.version++;state.project=state.projects.find(p=>p.id===$('projectSelect').value)||null;state.plan=null;state.jobs=[];state.assets=[];clearVideo();await refresh();draw()});
$('refresh').onclick=()=>work(()=>loadProjects());
$('projectForm').onsubmit=e=>{e.preventDefault();work(async()=>{
  const p=await api('/projects',{method:'POST',json:{title:$('title').value.trim(),brief:$('brief').value.trim(),duration_seconds:Number($('duration').value),ratio:$('ratio').value,language:$('language').value.trim()}});
  $('projectForm').reset();await loadProjects(p.id);message('Project created.');
})};
async function refresh(){
  if(!state.project){draw();return}
  const v=state.version,id=state.project.id,r='/projects/'+id;
  const [p,assets,jobs]=await Promise.all([api(r),api(r+'/assets'),api(r+'/jobs')]);
  if(v!==state.version||state.project?.id!==id)return;
  const changed=JSON.stringify([p,assets,jobs])!==JSON.stringify([state.project,state.assets,state.jobs]);
  state.project=p;state.assets=assets;state.jobs=jobs;
  const available=jobs.filter(j=>j.kind==='plan'&&j.status==='succeeded'&&j.result?.plan);
  const approved=available.find(j=>j.id===p.approved_job_id);
  const latest=available.slice().sort((a,b)=>String(b.created_at).localeCompare(String(a.created_at)))[0];
  const previous=state.plan?.id;state.plan=latest||approved||null;if(changed||previous!==state.plan?.id||!$('projectSelect').value)draw();
}
function approved(){return !!(state.plan&&state.project?.approved_job_id===state.plan.id&&state.project?.approved_digest===state.plan.result.digest)}
function draw(){
  document.querySelectorAll('[data-project]').forEach(el=>el.disabled=!state.project);
  $('approvalBadge').textContent=!state.project?'No project':approved()?'Plan approved':state.plan?'Awaiting approval':'No successful plan';
  const j=state.plan;
  if(j){
    const p=j.result.plan;
    $('planPreview').innerHTML='<h3>'+esc(p.title)+'</h3><p>'+esc(p.execution_mode)+' · '+esc(p.duration_seconds)+'s · '+esc(p.ratio)+'</p><b>Logline</b><p>'+esc(p.treatment.logline)+'</p><details><summary>Treatment & continuity bible</summary><p class="plantext">'+esc(p.treatment.treatment)+'</p><b>Character lock</b><p>'+esc(p.treatment.character_lock)+'</p><b>Visual lock</b><p>'+esc(p.treatment.visual_lock)+'</p></details><details><summary>Screenplay</summary><p class="plantext">'+esc(p.screenplay)+'</p></details><h3>Storyboard</h3>'+p.shots.map(s=>'<div class="shot"><b>'+esc(s.id)+' · '+esc(s.title)+' · '+esc(s.duration_seconds)+'s</b><p>'+esc(s.camera)+' — '+esc(s.description)+'</p></div>').join('')+'<p class="digest">SHA-256 '+esc(j.result.digest)+'</p>';
  }else $('planPreview').textContent='Select a project and create a plan.';
  $('approve').disabled=!j||approved();
  $('assetList').innerHTML=state.assets.length?state.assets.map(a=>'<span>'+esc(a.kind)+' · '+esc(a.name)+'</span>').join(''):'No media yet.';
  const old=Object.fromEntries([...$('shotInputs').querySelectorAll('select')].map(x=>[x.dataset.shot,x.value]));
  const visual=state.assets.filter(a=>a.kind==='image'||a.kind==='video');
  const shots=j?.result?.plan?.shots||[];
  $('shotInputs').innerHTML=shots.length?shots.map((s,i)=>'<label>'+esc(s.id)+' · '+esc(s.title)+'<select data-shot="'+esc(s.id)+'" required><option value="">Choose visual</option>'+visual.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.name)+'</option>').join('')+'</select></label>').join(''):'Create a successful plan first.';
  [...$('shotInputs').querySelectorAll('select')].forEach((el,i)=>{el.value=visual.some(a=>a.id===old[el.dataset.shot])?old[el.dataset.shot]:(visual[i%visual.length]?.id||'')});
  const oldAudio=$('audio').value;
  const audio=state.assets.filter(a=>a.kind==='audio');
  $('audio').innerHTML='<option value="">Silent film (no audio)</option>'+audio.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.name)+'</option>').join('');
  $('audio').value=audio.some(a=>a.id===oldAudio)?oldAudio:'';
  $('render').disabled=!approved()||!visual.length;
  $('jobList').innerHTML=state.jobs.length?state.jobs.map(j=>'<div class="job"><div><b>'+esc(j.kind==='plan'?'Planning':'MP4 render')+' · '+esc(j.status)+'</b><small>'+esc(j.stage||'')+' · '+esc(j.created_at||'')+'</small>'+(j.error?'<small>'+esc(j.error)+'</small>':'')+(j.result?.verified_decode?'<small class="success">'+esc(j.result.width)+'×'+esc(j.result.height)+' · '+esc(j.result.duration_seconds)+'s · verified decode</small>':'')+'</div><span class="status">'+esc(j.status)+'</span>'+(j.status==='queued'?'<button data-cancel="'+esc(j.id)+'">Cancel</button>':j.kind==='render'&&j.status==='succeeded'&&j.result?.verified_decode?'<button data-preview="'+esc(j.id)+'">Play / download</button>':'')+'</div>').join(''):'No jobs.';
}
$('planForm').onsubmit=e=>{e.preventDefault();work(async()=>{
  if(!state.project)return;const mode=$('mode').value;
  if(mode==='model_hub'&&!$('external').checked)throw Error('Confirm external model requests first.');
  await api(path()+'/plans',{method:'POST',json:{request_key:uid(),mode,approve_external:mode==='model_hub'&&$('external').checked,max_cost_usd:mode==='model_hub'?Number($('budget').value):0}});
  await refresh();message('Planning job queued. The worker will process it.');
})};
$('approve').onclick=()=>work(async()=>{
  if(!state.plan||!state.project)return;
  if(!window.confirm('Approve this exact production plan and its storyboard for rendering?'))return;
  const j=state.plan;await api(path()+'/approval',{method:'POST',json:{plan_job_id:j.id,digest:j.result.digest,revision:state.project.revision}});await refresh();message('Exact plan revision approved.');
});
$('demo').onclick=()=>work(async()=>{await api(path()+'/demo-assets',{method:'POST'});await refresh();message('Original demo images added.')});
$('uploadForm').onsubmit=e=>{e.preventDefault();work(async()=>{
  const f=$('file').files[0];if(!f||!$('rights').checked)throw Error('Select and confirm rights for a media asset.');
  if(f.size>25*1024*1024)throw Error('Maximum file size is 25 MiB.');
  const mime=f.type||({'mp4':'video/mp4','wav':'audio/wav','mp3':'audio/mpeg','m4a':'audio/mp4','jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png','webp':'image/webp'}[f.name.split('.').pop().toLowerCase()]);
  if(!mime)throw Error('Unsupported media format.');
  await api(path()+'/assets',{method:'POST',body:f,headers:{'Content-Type':mime,'X-Rights-Confirmed':'true','X-Asset-Name':f.name.replace(/[^\x20-\x7e]/g,'_')}});$('uploadForm').reset();await refresh();message('Authorized media uploaded.');
})};
$('renderForm').onsubmit=e=>{e.preventDefault();work(async()=>{
  if(!approved())throw Error('Approve the selected plan first.');
  const assets=Object.fromEntries([...$('shotInputs').querySelectorAll('select')].map(el=>[el.dataset.shot,el.value]));
  if(Object.values(assets).some(x=>!x))throw Error('Assign visual media to all shots.');
  await api(path()+'/renders',{method:'POST',json:{request_key:uid(),plan_job_id:state.plan.id,digest:state.plan.result.digest,assets,audio_id:$('audio').value||null}});
  await refresh();message('Actual FFmpeg render queued. No synthetic video status is shown.');
})};
$('jobList').onclick=e=>{const c=e.target.closest('[data-cancel]'),v=e.target.closest('[data-preview]');if(c)work(async()=>{await api('/jobs/'+c.dataset.cancel+'/cancel',{method:'POST'});await refresh();message('Queued job canceled.')});if(v)work(async()=>{
  const version=state.version;const blob=await api('/jobs/'+v.dataset.preview+'/download',{raw:true});if(version!==state.version)return;
  clearVideo();state.videoUrl=URL.createObjectURL(blob);$('video').src=state.videoUrl;$('video').hidden=false;
  const link=document.createElement('a');link.href=state.videoUrl;link.download='semar-'+v.dataset.preview+'.mp4';link.click();message('Verified MP4 loaded for playback and download.');
})};
setInterval(()=>{if(state.session&&!state.busy&&state.project)refresh().catch(e=>message('Refresh: '+e.message,true))},4000);
loadHealth();
