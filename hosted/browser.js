const historyRows=[...examples];
async function api(path,body){
  if(path.startsWith('verdicts?')) return [...historyRows];
  if(path==='audit/root') return {};
  if(path==='verify') return examples.find(v=>v.verdict_id===body.verdict_id).proof;
  let r;
  try { r=await lookup(body); } catch { throw Error('Registry unavailable. Try again or inspect a saved example below.'); }
  if(!r.ok) throw Error(r.status===404?'Release not found. Check the public name and exact version.':
    r.status===422?'Use the exact published version, for example idna==3.10.':'Registry unavailable. Try again or inspect a saved example below.');
  const v=await r.json();
  v.audit={index:'live'};
  historyRows.unshift(v);
  if(historyRows.length>50) historyRows.splice(44,1);
  return v;
}
el('export').onclick=e=>{
  e.preventDefault();
  const unique=new Map();
  for(const v of data){
    const id='pkg:'+v.ecosystem+'/'+v.name.replace('@','%40')+'@'+encodeURIComponent(v.version);
    if(unique.has(id))continue;
    const component={type:'library',name:v.name,version:v.version,purl:id,'bom-ref':id,
      properties:[{name:'packpahra:decision',value:v.action},{name:'packpahra:source',value:v.live?'metadata':'verified example'}]};
    if(v.tarball_sha256) component.hashes=[{alg:'SHA-256',content:v.tarball_sha256}];
    unique.set(id,component);
  }
  const doc={bomFormat:'CycloneDX',specVersion:'1.6',version:1,components:[...unique.values()]};
  const link=document.createElement('a');
  link.download='packpahra.cdx.json';
  link.href=URL.createObjectURL(new Blob([JSON.stringify(doc,null,2)],{type:'application/json'}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
