"""Emit canonical v1 workload hashes. Compare stdout under old/new source on the same host."""
import sys,hashlib,json
from aetherlife.models import initialize,step,metrics
from aetherlife.core import canonical
results=[]
for model,c in [('life',{'pattern':'random'}),('lenia',{'radius':5}),('ecology',{'population':80,'predators':15}),('genetics',{'population':80})]:
 for seed in range(5):
  s=initialize(model,{'width':24,'height':24,**c},seed)
  for i in range(100):step(s)
  results.append([model,seed,{k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in s.arrays.items()},hashlib.sha256(canonical(s.extra).encode()).hexdigest(),hashlib.sha256(canonical({k:g.bit_generator.state for k,g in s.rng.items()}).encode()).hexdigest(),metrics(s)])
print(canonical(results))
