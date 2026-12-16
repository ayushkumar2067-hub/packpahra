const historyRows=[...examples];
async function api(path,body){
  if(path.startsWith('verdicts?')) return [...historyRows];
  if(path==='audit/root') return {};
  if(path==='verify') return examples.find(v=>v.verdict_id===body.verdict_id).proof;
  const unavailable=()=>Object.assign(new Error('Registry unavailable. Try again or inspect a saved example below.'),{registryUnavailable:true});
  let r;
  try { r=await lookup(body); } catch { throw unavailable(); }
  if(r.status>=500) throw unavailable();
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

// A shortcut runs the exact same check as manual input.
const shortcuts = [
  ['allow','lodash@4.18.1'],
  ['quarantine','urllib3==1.26.4'],
  ['block','minimist@1.2.5']
];
for (const [action,spec] of shortcuts) {
  const button=add(el('examples'),'button','',action);
  button.type='button';
  button.dataset.spec=spec;
  button.setAttribute('aria-label',labels[action]+' example, check '+spec);
  icon(button,action);
  add(button,'strong',labels[action]);
  add(button,'small',spec);
  button.onclick=()=>{
    if(el('submit').disabled) return;
    el('spec').value=spec;
    el('check').requestSubmit();
  };
}

function busy(checking) {
  el('refresh').disabled=checking;
  for (const button of el('examples').children) button.disabled=checking;
}

function report(v, prefix) {
  const spec=releaseName(v);
  message(prefix+' · '+spec+' · '+labels[v.action]+' · '+v.explanation);
  el('feedback').dataset.action=v.action;
}

async function lookupFailure(spec,error,input) {
  const saved=examples.find(v=>releaseName(v)===spec);
  if(saved && error.registryUnavailable){
    clearInputs();
    report(saved,'Registry unavailable. Showing saved example');
    await load(saved,true);
  } else {
    message(error.message,true);
    input.focus();
  }
}
