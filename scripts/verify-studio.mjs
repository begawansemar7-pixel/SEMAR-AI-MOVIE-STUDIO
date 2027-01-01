import {readFileSync,existsSync} from "node:fs";
import {createHash} from "node:crypto";
import {fileURLToPath} from "node:url";
import path from "node:path";
import vm from "node:vm";
import {execFileSync} from "node:child_process";
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"../apps/studio-web");
const read=(p)=>readFileSync(path.join(root,p));
const sandbox={window:{}}; vm.createContext(sandbox);
for (const file of ["app.js","muse.js","craft.js","muse-catalog.js","craft-data.js"]){
  execFileSync(process.execPath,["--check",path.join(root,file)],{stdio:"inherit"});
}
for (const file of ["muse-catalog.js","craft-data.js"]) vm.runInContext(read(file).toString("utf8"),sandbox);
const catalog=sandbox.window.MUSE_CATALOG, recipes=sandbox.window.MUSE_CRAFT;
const assert=(ok,msg)=>{if(!ok)throw new Error(msg)};
assert(catalog.length===82,"Expected 82 imported documents/data files");
assert(catalog.filter(r=>r.kind==="skill").length===32,"Expected 32 SKILL.md files");
assert(catalog.filter(r=>r.kind==="license").length===4,"Expected four license notices");
assert(catalog.filter(r=>r.path.startsWith("references/directors/")&&!r.path.endsWith("INDEX.md")).length===16,"Expected 16 profiles");
assert(catalog.filter(r=>r.path.startsWith("references/roles/")).length===8,"Expected eight film-crew role documents");
assert(recipes.length===131&&new Set(recipes.map(r=>r.id)).size===131,"Expected 131 unique craft recipes");
for (const r of catalog) {
  const b=read(r.file);const sha=createHash("sha1").update(Buffer.from("blob "+b.length+"\0")).update(b).digest("hex");
  assert(sha===r.sha,`Upstream content mismatch: ${r.file}`);
}
for (const r of recipes) assert(catalog.some(d=>d.id===r.source),`Missing recipe source: ${r.id}`);
for(const asset of ["assets/noir.webp","assets/temple.webp"]) assert(existsSync(path.join(root,asset)),`Missing ${asset}`);
for(const file of ["index.html","app.js","muse.js","style.css","craft.js"]){
  const source=read(file).toString("utf8");
  assert(!/appgprj_|appgdep_|chatgpt\.site|Henri Setiawan|Welcome back, Henri/.test(source),`Private site/user metadata found in ${file}`);
}
console.log("OK: 5 JavaScript syntax checks; 82 Git blob hashes, 32 skills, 4 licenses, 16 profiles, 8 role references, 131 recipes and portable assets verified.");
