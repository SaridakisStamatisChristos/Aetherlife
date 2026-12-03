"""Execute shipped Campaign H plans with serial and parallel workers and audit payload equality."""
import hashlib,json,sys
from pathlib import Path
from aetherlife.research import discover,hypotheses,read_plan
from aetherlife.storage import json_write


def hashes(path):
    return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in path.rglob('*') if p.is_file() and p.name!='manifest.json'}


def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);plans=Path(__file__).parent/'plans';result={}
    for name,fn in [('discovery',discover),('hypotheses',hypotheses)]:
        plan=read_plan(plans/f'{name}.json');a=out/(name+'-serial');b=out/(name+'-parallel')
        if fn(plan,a)!=fn(plan,b,workers=2) or hashes(a)!=hashes(b):raise ArithmeticError('serial/parallel research mismatch')
        result[name]=dict(payload_hashes=hashes(a),serial_manifest=json.loads((a/'manifest.json').read_text()),parallel_manifest=json.loads((b/'manifest.json').read_text()))
    json_write(out/'equivalence.json',result)
    return result

if __name__=='__main__':main(sys.argv[1])
