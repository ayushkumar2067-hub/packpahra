import http from 'k6/http'
import {check} from 'k6'
export const options={vus:50,duration:'30s',summaryTrendStats:['med','p(95)','p(99)'],thresholds:{checks:['rate==1']}}
function ask(){
 return http.post('http://verdict:8000/v1/verdicts',JSON.stringify({name:'lodash',version:'4.17.21'}),{headers:{'Content-Type':'application/json'}})
}
export function setup(){if(ask().status!==200)throw Error('warmup failed')}
export default function(){
 const r=ask()
 check(r,{'allow and cached':r=>r.status===200 && r.headers['X-Cache']==='HIT' && r.json('action')==='allow'})
}
