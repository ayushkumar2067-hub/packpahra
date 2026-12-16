// Public advisory checks only. Never download, install or execute package content.
async function lookup({ecosystem, name, version}) {
  const py=ecosystem==='pypi';
  const validName=py?/^[a-z0-9](?:[a-z0-9._-]*[a-z0-9])?$/i:/^(?:@[a-z0-9][a-z0-9._-]*\/)?[a-z0-9_][a-z0-9._-]*$/;
  if(!['npm','pypi'].includes(ecosystem)||typeof name!=='string'||name.length>214||!validName.test(name)||
    typeof version!=='string'||version.length>100||!/^[0-9][a-zA-Z0-9.+!_-]*$/.test(version)) return Response.json({}, {status:422});
  if(py) name=name.toLowerCase().replace(/[-_.]+/g,'-');
  const url=py?'https://pypi.org/pypi/'+name+'/'+encodeURIComponent(version)+'/json':
    'https://registry.npmjs.org/'+encodeURIComponent(name)+'/'+encodeURIComponent(version);
  const get=(url,opts={})=>fetch(url,{...opts,signal:AbortSignal.timeout(9500),redirect:'error',credentials:'omit'});
  const res=await get(url);
  if(!res.ok) return Response.json({}, {status:res.status===404?404:502});
  const meta=await res.json(), info=py?meta.info:meta;
  if(info.version!==version||(py?info.name.toLowerCase().replace(/[-_.]+/g,'-'):info.name)!==name)
    return Response.json({}, {status:422});
  const advisories=[];
  let osv_status='unavailable';
  try{
    const resp=await get('https://api.osv.dev/v1/query',{method:'POST',headers:{'content-type':'application/json'},
      body:JSON.stringify({package:{name,ecosystem:py?'PyPI':'npm'},version})});
    if(!resp.ok) throw Error();
    const result=await resp.json();
    if(!result||typeof result!=='object'||Array.isArray(result)||result.error||result.next_page_token||
       (result.vulns!==undefined&&!Array.isArray(result.vulns))) throw Error();
    for(const item of result.vulns||[]){
      if(!item?.id||typeof item.id!=='string') throw Error();
      if(item.withdrawn) continue;
      const malicious=[item.id,...(item.aliases||[])].some(id=>id.startsWith('MAL-'));
      advisories.push({id:item.id,severity:(item.database_specific?.severity||'UNKNOWN').toUpperCase(),malicious});
    }
    osv_status='checked';
  }catch{ /* Incomplete checks never produce allow. */ }
  const critical=advisories.find(a=>a.malicious||a.severity==='CRITICAL');
  const review=advisories.find(a=>a.severity==='HIGH')||advisories.find(a=>!['MODERATE','MEDIUM','LOW'].includes(a.severity));
  const retired=py?info.yanked:info.deprecated;
  const action=critical?'block':review||retired||osv_status!=='checked'?'quarantine':'allow';
  const explanation=critical?'Critical or malicious advisory '+critical.id:
    osv_status!=='checked'?'OSV could not complete the check. Retry before relying on this release.':
    review?'Review advisory '+review.id+' ('+review.severity+')'+(review.severity==='HIGH'?'. High severity requires review.':'. Severity is unclassified, so review is required.'):retired?'Publisher withdrew or deprecated this release':
    'No blocking advisory found in this metadata check. Verify the archive with the full gateway before installing.';
  return Response.json({ecosystem,name,version,action,explanation,advisories,osv_status,
    live:true,created_at:new Date().toISOString(),verdict_id:crypto.randomUUID(),risk_score:null},
    {headers:{'Cache-Control':'no-store'}});
}
