'use strict';
const el = id => document.getElementById(id);
const releaseName=v=>v.ecosystem==='pypi'?v.name+'=='+v.version:v.name+'@'+v.version;
const actions = ['allow','quarantine','block'];
const labels = {allow:'Allow', quarantine:'Quarantine', block:'Block'};
const time = new Intl.DateTimeFormat(undefined,{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false});
const percent = new Intl.NumberFormat(undefined,{style:'percent',minimumFractionDigits:1,maximumFractionDigits:1});
const count = new Intl.NumberFormat();
const narrow = () => matchMedia('(max-width:900px)').matches;
let data = [], sequence = 0, inspection = 0;

// Keep the search and action filter in the address bar so a filtered view can be shared or reloaded.
function syncURL() {
  const params=new URLSearchParams(location.search);
  for(const [key,value] of [['q',el('search').value.trim()],['action',el('filter').value]]) {
    if(value) params.set(key,value); else params.delete(key);
  }
  const query=params.toString();
  history.replaceState(history.state,'',location.pathname+(query?'?'+query:'')+location.hash);
}
function restoreURL() {
  const params=new URLSearchParams(location.search);
  el('search').value=(params.get('q')||'').slice(0,214);
  el('filter').value=actions.includes(params.get('action'))?params.get('action'):'';
}

function add(parent,tag,text='',style='') {
  const node = document.createElement(tag);
  node.textContent = text;
  if (style) node.className = style;
  parent.append(node);
  return node;
}

function icon(parent,id) {
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg');
  const use=document.createElementNS(ns,'use');
  svg.setAttribute('aria-hidden','true');
  use.setAttribute('href','#'+id);
  svg.append(use);
  parent.prepend(svg);
}

async function api(path,body) {
  const response=await fetch('/v1/'+path,body ? {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  } : {});
  if(response.status===404) throw new Error('Release or comparison archive not found. Check the name and exact version, then try again.');
  if(!response.ok) throw new Error(response.status===422 ?
    'Enter an exact release, such as lodash@4.18.1 or idna==3.10.' :
    'Couldn’t retrieve this release. Check the name, version and registry connection.');
  return response.json();
}

function copyButton(parent,label,value) {
  const btn=add(parent,'button','Copy','copy');
  btn.setAttribute('aria-label','Copy '+label);
  icon(btn,'copy');
  btn.onclick=async()=>{
    try { await navigator.clipboard.writeText(value); btn.textContent='Copied'; }
    catch { btn.textContent='Select text to copy'; }
    setTimeout(()=>{ btn.textContent='Copy';icon(btn,'copy'); },2200);
  };
}

function badge(parent,action) {
  const b=add(parent,'span',labels[action],'badge '+action);
  icon(b,action);
}

function overview(audit) {
  el('summary').textContent='Latest '+data.length+' decisions · '+audit.count+' audit entries';
  el('cards').replaceChildren();
  const counts=[];
  for(const action of actions) {
    const total=data.filter(v=>v.action===action).length;
    const button=add(el('cards'),'button','','stat '+action);
    const label=add(button,'span',labels[action],'stat-label');
    icon(label,action);
    add(button,'strong',count.format(total));
    button.type='button';
    button.setAttribute('aria-label',labels[action]+', '+count.format(total)+' decisions. Filter the list');
    counts.push(total+' '+labels[action]);
    button.dataset.action=action;
    button.onclick=()=>{
      el('filter').value=el('filter').value===action?'':action;
      filter();
    };
  }
  const strip=el('strip');
  strip.replaceChildren();
  strip.setAttribute('aria-label','Oldest to newest. '+counts.join(', '));
  for(const v of [...data].reverse()) {
    const tick=add(strip,'i','',v.action);
    tick.setAttribute('aria-hidden','true');
    tick.title='#'+v.audit.index+' · '+releaseName(v)+' · '+labels[v.action];
  }
  if(!data.length) add(strip,'small','No decisions yet');
  el('root').textContent=audit.root || 'No entries yet';
  const root=el('root').parentNode;
  root.querySelector('.copy')?.remove();
  if(audit.root) copyButton(root,'Merkle root',audit.root);
}

async function load(preferred,focus=false) {
  const request=++sequence;
  el('refresh').disabled=true;
  try {
    const [list,audit]=await Promise.all([api('verdicts?limit=100'),api('audit/root')]);
    if(request!==sequence) return;
    data=list;
    overview(audit);
    el('status').textContent='Local API connected';
    el('status').className='online';
    render(preferred,focus);
  } catch {
    if(request!==sequence) return;
    el('status').className='bad';
    el('status').textContent='API unavailable';
    message('Couldn’t reach the audit log, so these records may be out of date. Check that the stack is running, then select Refresh.',true);
    if(preferred) inspect(preferred,null,focus);
  } finally {
    if(request===sequence) el('refresh').disabled=false;
  }
}

function render(preferred,focus=false) {
  const rows=el('rows'), action=el('filter').value, term=el('search').value.trim().toLowerCase();
  const list=data.filter(v=>(!action||v.action===action)&&(releaseName(v)).toLowerCase().includes(term));
  const fragment=document.createDocumentFragment();
  let match;
  for(const v of list) {
    const tr=add(fragment,'tr');
    const btn=add(add(tr,'td'),'button',v.name,'package');
    btn.type='button';
    btn.setAttribute('translate','no');
    add(btn,'small',(v.ecosystem==='pypi'?'PyPI · ':'')+v.version);
    btn.setAttribute('aria-label','Inspect '+releaseName(v)+' entry '+v.audit.index);
    badge(add(tr,'td'),v.action);
    add(tr,'td',v.risk_score==null?'Policy':percent.format(v.risk_score),'risk');
    const date=new Date(v.created_at);
    const stamp=add(tr,'td',time.format(date),'when');
    stamp.title=date.toLocaleString();
    icon(add(tr,'td','','go'),'chevron');
    tr.inspect=focus=>inspect(v,tr,focus);
    tr.onclick=()=>inspect(v,tr,true);
    if(v.verdict_id===preferred?.verdict_id) match=tr;
  }
  rows.replaceChildren(fragment);
  for(const button of el('cards').children) button.setAttribute('aria-pressed',String(button.dataset.action===action));
  el('count').textContent=count.format(list.length)+' of '+count.format(data.length)+' decisions';
  el('clear').hidden=!action&&!term;
  syncURL();
  const empty=el('empty');
  empty.hidden=list.length>0;
  empty.replaceChildren();
  if(!list.length) {
    add(empty,'strong',data.length?'No matching releases':'No verdicts yet');
    add(empty,'p',data.length?'Try another name or action, or clear the filters to see all '+count.format(data.length)+' decisions.':'Each check downloads the exact release and adds a signed decision to the audit log.');
    const cta=add(empty,'button',data.length?'Clear filters':'Check a release',data.length?'':'primary');
    cta.type='button';
    cta.onclick=()=>data.length?el('clear').click():el('spec').focus();
  }
  el('scroll').scrollTop=0;
  if(preferred || list.length) {
    inspect(preferred||list[0],preferred?match:rows.firstChild,focus);
    if(match && !focus) match.scrollIntoView({block:'nearest'});
  } else {
    inspection++;
    el('detail').textContent='No verdict selected.';
  }
}

function inspect(v,tr,focus) {
  const token=++inspection;
  el('rows').querySelector('.selected')?.classList.remove('selected');
  el('rows').querySelector('[aria-current]')?.removeAttribute('aria-current');
  if(tr) {
    tr.classList.add('selected');
    tr.querySelector('button').setAttribute('aria-current','true');
  }
  const panel=el('detail');
  panel.replaceChildren();
  const back=add(panel,'button','Back to list','back');
  back.type='button';
  icon(back,'arrow');
  back.onclick=()=>{
    const row=el('rows').querySelector('.selected .package')||el('search');
    row.scrollIntoView({block:'center'});
    row.focus({preventScroll:true});
  };
  const meta=add(panel,'div','','meta');
  add(meta,'span','Audit entry #'+v.audit.index);
  badge(meta,v.action);
  const title=add(panel,'h2',v.name);
  title.setAttribute('translate','no');
  add(title,'small',(v.ecosystem==='pypi'?'==':'@')+v.version);
  if(v.filename) add(panel,'code',v.filename);
  if(v.previously_missing) add(panel,'p','Previously missing agent suggestion');
  const reason=v.explanation.trim().replace(/\. ([a-z])/g,(_,letter)=>". "+letter.toUpperCase());
  add(panel,'p',reason[0].toUpperCase()+reason.slice(1)+(/[.!?]$/.test(reason)?'':'.'));
  add(panel,'small','OSV · '+v.osv_status.replaceAll('_',' ')+(v.simulated_age?' · Simulated demo age':''));
  const proof=add(panel,'div','Checking signatures…','evidence');
  proof.setAttribute('role','status');
  verify(v,proof,token);
  if(v.advisories?.length) {
    add(panel,'h3','OSV advisories');
    for(const a of v.advisories) {
      add(add(panel,'div',a.id,'row'),'strong',a.severity);
    }
  }
  const trace=v.sandbox;
  add(panel,'h3','Sandbox');
  const state=add(panel,'div','Hook trace','row');
  add(state,'strong',trace.status.replaceAll('_',' '));
  if(trace.sb_exec_shell!==undefined) {
    for(const [key,label] of [['sb_exec_shell','Shell started'],['sb_secret_reads','Secret path accessed'],['sb_connect_attempts','Network attempted']]) {
      add(add(panel,'div',label,'row'),'strong',trace[key]?'Yes':'No');
    }
  }
  if(v.parent_verdict_id) {
    const row=add(panel,'div','Original quarantine','row');
    copyButton(row,'original verdict ID',v.parent_verdict_id);
    add(panel,'code',v.parent_verdict_id);
  }
  if(trace.status==='pending') {
    const btn=add(panel,'button','Check trace result');
    btn.type='button';
    btn.onclick=async()=>{
      btn.disabled=true;
      try {
        const next=await api('verdicts/'+v.verdict_id+'/followup');
        if(inspection!==token) return;
        if(next.verdict_id===v.verdict_id) { btn.textContent='Still pending · Retry';return; }
        clearInputs();
        message(next.name+'@'+next.version+' · '+labels[next.action]);
        await load(next,true);
      } catch { btn.textContent='Trace unavailable · Retry'; }
      finally { btn.disabled=false; }
    };
  }
  if(v.ecosystem==='pypi') {
    add(panel,'small','PyPI wheel policy only. The npm model does not score Python packages.');
  } else {
  add(panel,'h3','Model signals · SHAP');
  const max=Math.max(.001,...v.top_features.map(f=>Math.abs(f.shap)));
  for(const f of v.top_features) {
    const row=add(panel,'div',f.feature.replaceAll('_',' '),'row signal');
    const bar=add(add(row,'span','','track'),'i','',f.shap>0?'up':'');
    bar.style.width=100*Math.abs(f.shap)/max+'%';
    add(row,'code',(f.shap>0?'+':'')+f.shap.toFixed(3));
  }
  add(panel,'small','Positive values raise the model score. Policy determines the action.');
  }
  for(const [label,value] of [[v.filename?'Wheel SHA-256':'Tarball SHA-256',v.tarball_sha256],['Verdict ID',v.verdict_id]]) {
    copyButton(add(panel,'h3',label,'between'),label,value);
    add(panel,'code',value);
  }
  if(focus && matchMedia('(max-width:900px)').matches) {
    panel.focus({preventScroll:true});
    panel.scrollIntoView({block:'start'});
  }
}

async function verify(v,note,token) {
  try {
    const r=await api('verify',{verdict_id:v.verdict_id});
    if(token!==inspection) return;
    const failures=Object.entries({Ed25519:r.ed25519,'ML-DSA-65':r.ml_dsa_65,'audit chain':r.chain_ok}).filter(([,ok])=>!ok).map(([name])=>name);
    note.classList.add(failures.length?'bad':'good');
    note.textContent=failures.length?'Verification failed for '+failures.join(', '):'Ed25519, ML-DSA-65 and chain verified';
    icon(note,failures.length?'block':'shield');
  } catch { note.textContent='Verification unavailable. Refresh to retry.'; }
}

function message(text,error=false) {
  el('feedback').textContent=text;
  el('feedback').classList.toggle('error',error);
}
function clearInputs() { el('filter').value='';el('search').value=''; }
function filter() { message('');render(); }
el('check').onsubmit=async e=>{
  e.preventDefault();
  if(el('submit').disabled) return;
  const input=el('spec'),spec=input.value.trim(),sep=spec.includes('==')?'==':'@',at=spec.lastIndexOf(sep);
  input.removeAttribute('aria-invalid');
  if(at<1 || at+sep.length>=spec.length) {
    input.setAttribute('aria-invalid','true');
    message('Enter a package and exact version, such as lodash@4.18.1.',true);
    input.focus();return;
  }
  input.readOnly=true;
  el('submit').disabled=true;
  el('submit').textContent='Checking…';
  message('Checking '+spec+'…');
  try {
    const v=await api('verdicts',{ecosystem:sep==='=='?'pypi':'npm',name:spec.slice(0,at),version:spec.slice(at+sep.length),client:'dashboard'});
    clearInputs();
    message(spec+' · '+labels[v.action]+' · '+v.explanation);
    await load(v,true);
  } catch(err) { message(err.message,true);input.focus(); }
  finally {
    input.readOnly=false;
    el('submit').disabled=false;
    el('submit').textContent='Check package';
    icon(el('submit'),'arrow');
    el('submit').append(el('submit').firstChild);
  }
};
el('refresh').onclick=()=>{message('');load();};
el('spec').oninput=()=>{el('spec').removeAttribute('aria-invalid');message('');};
el('clear').onclick=()=>{clearInputs();filter();el('search').focus();};
el('search').oninput=el('filter').onchange=filter;
document.addEventListener('keydown',event=>{
  if(event.key==='/' && !event.metaKey && !event.ctrlKey && !event.altKey && !event.target.matches('input,select,textarea')) {
    event.preventDefault();el('search').focus();
  }
});
// Arrow keys move the selection through the list. Enter opens the selected record in the detail panel.
el('rows').addEventListener('keydown',event=>{
  const tr=event.target.closest?.('.package')?.closest('tr');
  if(!tr || event.metaKey || event.ctrlKey || event.altKey) return;
  if(event.key==='ArrowDown' || event.key==='ArrowUp') {
    const next=event.key==='ArrowDown'?tr.nextElementSibling:tr.previousElementSibling;
    if(!next) return;
    event.preventDefault();
    next.inspect(false);
    next.querySelector('.package').focus();
  } else if(event.key==='Enter') {
    event.preventDefault();
    tr.inspect(true);
    el('detail').focus({preventScroll:!narrow()});
  }
});
el('detail').addEventListener('keydown',event=>{
  if(event.key!=='Escape') return;
  const row=el('rows').querySelector('.selected .package');
  if(row) { event.preventDefault();row.focus(); }
});
restoreURL();
load();
