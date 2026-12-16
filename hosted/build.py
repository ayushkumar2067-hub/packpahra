"""Build a standalone Cloudflare Worker from the PackPahra dashboard."""
import json,sys
from pathlib import Path
here=Path(__file__).parent
base=here.parent/'verdict/app'
html=(base/'dashboard.html').read_text().replace('href="/v1/inventory" download','id="export" href="#"').replace('Export recent reviewed releases','Export session releases')
html=html.replace('<form id="check"', '''<p class="notice">Inspect six verified examples below or check a public release against its registry and OSV. Live lookups send the name and version directly from your browser to those services and skip archive scanning, signing and sandbox execution. <a href="https://github.com/ayushkumar2067-hub/packpahra">Full gateway on GitHub</a></p>
<form id="check"''').replace('>Refresh</button>', '>Reset demo</button>').replace('Merkle root','Session').replace('Waiting for audit data…','Live lookups stay in this tab until reset.')
css=(base/'ui/console.css').read_text()+"""
.notice{color:var(--quiet);font-size:1rem;max-width:95ch;margin:0 0 20px;line-height:1.55}
.notice a{color:var(--mint)}.notice a:hover{text-decoration:underline}
#detail p, #feedback{overflow-wrap:anywhere}
#detail .row{overflow-wrap:anywhere}
"""
js=(base/'ui/console.js').read_text()
js=js[:js.index('async function api(')]+'const examples='+ (here/'examples.json').read_text()+';\n'+(here/'lookup.js').read_text()+(here/'browser.js').read_text()+js[js.index('function copyButton'):]
def sub(a,b):
    global js
    assert a in js,a
    js=js.replace(a,b)
sub("'Latest '+data.length+' decisions · '+audit.count+' audit entries'", "'6 verified examples · '+(data.length-6)+' live lookups'")
js=js[:js.index("  el('root').textContent")]+js[js.index('}\n\nasync function load'):]
sub("Local API connected","Public demo")
sub("'Audit entry #'+v.audit.index","v.live?'Live metadata check':'Verified example #'+v.audit.index")
sub('const reason=v.explanation.trim()',"""const reason=(v.explanation.length>280?v.explanation.split('. ')[0]+' · '+v.advisories.length+' advisories listed below':v.explanation).trim()""")
sub('verify(v,proof,token);',"""if(v.live) proof.textContent='Advisory screening only · Unsigned';
  else verify(v,proof,token);""")
sub("  const trace=v.sandbox;", """  if(!v.live){
  const trace=v.sandbox;""")
sub("  if(focus && matchMedia", "  }\n  if(focus && matchMedia")
sub('Ed25519, ML-DSA-65 and chain verified','Both signatures and audit chain verified at capture')
sub("el('refresh').onclick=()=>{message('');load();};","el('refresh').onclick=()=>{historyRows.splice(0,historyRows.length,...examples);clearInputs();el('spec').value='';message('');load(examples.at(-1));};")
sub("message('Checking '+spec+'…');","el('refresh').disabled=true;message('Checking '+spec+'…');")
sub("input.readOnly=false;","el('refresh').disabled=false;input.readOnly=false;")
sub("load();\n","load(examples.at(-1));\n")
assets={'/':['text/html',html],'/ui/console.js':['text/javascript',js],'/ui/console.css':['text/css',css]}
Path(sys.argv[1]).write_text('const assets='+json.dumps(assets)+';\n'+(here/'worker.mjs').read_text())
