"""Build a standalone Cloudflare Worker from the PackPahra dashboard."""
import json,re,sys
from pathlib import Path
here=Path(__file__).parent
base=here.parent/'verdict/app'
html=re.sub(r'<link rel="icon"[^>]*>\n','',(base/'dashboard.html').read_text()).replace('data-tip="Refresh the audit log"','data-tip="Reset the demo"').replace('href="/v1/inventory" download','id="export" href="#"').replace('Export recent reviewed releases','Export session releases')
html=html.replace('<form id="check"', '''<p class="notice">Check a public release against npm or PyPI and OSV. Your browser sends them the name and version. Live checks skip archive scanning, signing and sandbox execution. <a href="https://github.com/ayushkumar2067-hub/packpahra">Full gateway on GitHub</a> · <a href="/demo">Watch the demo</a></p>
<div class="quick"><span id="try-label">Try a live example</span><div id="examples" role="group" aria-labelledby="try-label"></div></div>
<form id="check"''' ).replace('>Refresh</button>', '>Reset demo</button>').replace('Merkle root','Session').replace('Waiting for audit data…','This tab keeps the last 44 live lookups until you reset or reload.')
css=(base/'ui/console.css').read_text()+"""
.notice{color:var(--quiet);font-size:1rem;max-width:75ch;margin:0 0 20px;line-height:1.55}
.notice a{color:var(--mint)}.notice a:hover{text-decoration:underline}
#detail p, #feedback{overflow-wrap:anywhere}
#detail .row{overflow-wrap:anywhere}
.quick,#examples{display:flex;gap:10px;align-items:center}
.quick{margin-bottom:14px;flex-wrap:wrap}
#try-label{font-weight:550;color:var(--quiet);margin-right:6px}
#examples{flex-wrap:wrap}
#examples button{border-color:color-mix(in srgb,var(--tone) 35%,var(--line));background:color-mix(in srgb,var(--tone) 6%,var(--panel));color:var(--tone);min-height:46px}
#examples button:hover:not(:disabled){background:color-mix(in srgb,var(--tone) 15%,var(--panel));border-color:var(--tone)}
#examples small{font:13px var(--mono);color:var(--ink)}
#feedback[data-action=block]{color:var(--rose)}
#feedback[data-action=quarantine]{color:var(--amber)}
@media(max-width:780px){
  #examples{width:100%;display:grid;grid-template-columns:1fr 1.22fr 1fr;gap:6px}
  #examples button{padding:8px 2px;flex-direction:column;gap:3px;min-width:0}
  #examples small{font-size:clamp(10px,2.8vw,13px);overflow-wrap:anywhere}
  #examples strong{font-size:clamp(12px,3.5vw,14px)}
  #spec{font-size:16px}
}
@media(max-width:360px){
  #examples{grid-template-columns:1fr}
  #examples button{flex-direction:row;padding:8px 10px;gap:6px}
  #examples small{font-size:12px;margin-left:auto}
  #spec::placeholder{font-size:13px}
}
"""
js=(base/'ui/console.js').read_text()
js=js[:js.index('async function api(')]+'const examples='+ (here/'examples.json').read_text()+';\n'+(here/'lookup.js').read_text()+(here/'browser.js').read_text()+js[js.index('function copyButton'):]
def sub(a,b):
    global js
    assert a in js,a
    js=js.replace(a,b)
sub("'Latest '+data.length+' decisions · '+audit.count+' audit entries'", "'6 verified examples · '+(data.length-6)+' live lookups'")
js=js[:js.index("  el('root').textContent")]+js[js.index('}\n\nasync function load'):]
sub("if(match && !focus) match.scrollIntoView({block:'nearest'});", """if(match) {
      const scroll=el('scroll');
      scroll.scrollTop=Math.max(0,match.getBoundingClientRect().bottom-scroll.getBoundingClientRect().bottom);
    }""")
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
sub("message('Checking '+spec+'…');","busy(true);message('Checking '+spec+'…');")
sub("input.readOnly=false;","busy(false);input.readOnly=false;")
sub("message(spec+' · '+labels[v.action]+' · '+v.explanation);", "report(v,'Live result');")
sub("message(err.message,true);input.focus();", "await lookupFailure(spec,err,input);")
sub("el('feedback').textContent=text;", "delete el('feedback').dataset.action;el('feedback').textContent=text;")
sub("el('spec').value='';message('');", "el('spec').value='';el('spec').removeAttribute('aria-invalid');message('');")
sub("+' live lookups'", "+(data.length===7?' live lookup':' live lookups')")
sub("load();\n","load(examples.at(-1));\n")
icon = '<link rel="icon" type="image/svg+xml" href="/shield.svg">'
def page(source):
    return ['text/html',source.replace('</head>',icon+'\n</head>')]
assets={'/shield.svg':['image/svg+xml',(here/'shield.svg').read_text()],
        '/demo':page((here/'demo.html').read_text()),
        '/ui/demo.js':['text/javascript','const narration='+(here/'narration.json').read_text()+';\n'+(here/'demo.js').read_text()],
        '/':page(html),'/ui/console.js':['text/javascript',js],'/ui/console.css':['text/css',css]}
Path(sys.argv[1]).write_text('const assets='+json.dumps(assets)+';\n'+(here/'worker.mjs').read_text())
