// Each install uses an isolated npm cache, no lifecycle scripts, and an exact version.
import {mkdtempSync,rmSync,writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {spawnSync} from 'node:child_process'
import assert from 'node:assert/strict'
const api='http://127.0.0.1:8000', registry='http://localhost:8081'
async function post(path,body){
  const response=await fetch(api+'/v1/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  assert.equal(response.status,200,path)
  return [await response.json(),response.headers.get('X-Cache')]
}
let previous
for (const [name,version,expected] of [
 ['lodash','4.17.21','allow'],['lodash','4.17.21','allow'],
 ['pp-demo-tokengrab','1.0.0','block'],['pp-demo-mailer','1.0.15','allow'],
 ['pp-demo-mailer','1.0.16','quarantine'],['react-form-guard-pro','0.0.1','block']
]){
 const cwd=mkdtempSync(join(tmpdir(),'packpahra-'))
 try{
   writeFileSync(join(cwd,'package.json'),'{"private":true}')
   const spec=name+'@'+version
   const run=spawnSync('npm',['install',spec,'--registry',registry,'--cache',join(cwd,'cache'),'--no-audit','--no-fund','--ignore-scripts','--fetch-retries=0'],{cwd,encoding:'utf8',timeout:90000})
   if(expected==='allow') assert.equal(run.status,0,run.stderr)
   else {assert.notEqual(run.status,0);assert.match(run.stderr,/E403/)}
   const [v,cache]=await post('verdicts',{name,version})
   assert.equal(v.action,expected)
   if(name==='lodash' && previous){assert.equal(cache,'HIT');assert.equal(v.verdict_id,previous)}
   previous=v.verdict_id
   const [proof]=await post('verify',{verdict_id:previous})
   assert.ok(proof.ed25519 && proof.ml_dsa_65 && proof.chain_ok)
   console.log(spec,expected.toUpperCase(),cache,v.reasons.join(' • '),previous,'Ed25519 + ML-DSA-65 + chain OK')
 }finally{rmSync(cwd,{recursive:true,force:true})}
}
console.log(await (await fetch(api+'/v1/audit/root')).json())
