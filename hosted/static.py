"""Export the hosted dashboard as static files for Vercel or any static host.

Usage: python3 hosted/build.py /tmp/worker.mjs && python3 hosted/static.py /tmp/worker.mjs /tmp/packpahra
The output folder gets the same pages and security headers as the Worker, plus a vercel.json.
"""
import json,re,sys
from pathlib import Path
src=Path(sys.argv[1]).read_text()
out=Path(sys.argv[2])
assets=json.loads(src[len('const assets='):src.index(';\n')])
names={'/':'index.html','/demo':'demo.html'}
for path,(_,body) in assets.items():
    file=out/names.get(path,path.lstrip('/'))
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(body)
csp=re.search(r"'content-security-policy':\"([^\"]+)\"",src)[1]
headers=[{'key':'Content-Security-Policy','value':csp},{'key':'X-Content-Type-Options','value':'nosniff'},
         {'key':'Referrer-Policy','value':'no-referrer'},{'key':'Cache-Control','value':'no-cache'}]
(out/'vercel.json').write_text(json.dumps({'cleanUrls':True,'headers':[{'source':'/(.*)','headers':headers}]},indent=2)+'\n')
print(f'Wrote {len(assets)} files and vercel.json to {out}')
