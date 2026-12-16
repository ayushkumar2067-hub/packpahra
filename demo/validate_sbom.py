"""Check generated evidence against the CycloneDX 1.6 JSON schema."""
import json,sys,httpx,jsonschema
from pathlib import Path
schema=httpx.get("https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/bom-1.6.schema.json",timeout=30)
schema.raise_for_status()
for path in sys.argv[1:]:
    doc=json.loads(Path(path).read_text())
    jsonschema.Draft7Validator(schema.json()).validate(doc)
    print(path,len(doc["components"]),"components validated")
