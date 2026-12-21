import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
import json,sys; pass
from static import *
d=json.load(open(sys.argv[1])); pid=sys.argv[2]; top=d['class']; verbose=len(sys.argv)>3
def short(x): return x.split('.')[-1]
rows=[]
NEWC={'actuator':'Geometry.Robotics.Vendors.HarmonicDrive.FHA25C','link':'Geometry.Robotics.Links.OffsetHollowLink'}
for r in d['results']:
    if 'error' in r: continue
    for mode in ('full','masked'):
        newc=r['new'] if isinstance(r.get('new'),str) and '.' in r['new'] else NEWC.get(r.get('label'))
        o,cl,u=predict(pid,top,r['param'],mode,newc)
        o=set(d['outputs']) if o=='ALL' else o
        cls={short(x) for x in cl}; gt=set(r['changed_classes']); go=set(r['changed_outputs'])
        rows.append(dict(param=r.get('label',r['param']),mode=mode,op=len(o),ot=len(go),oh=len(o&go),cp=len(cls),ct=len(gt),ch=len(cls&gt),miss=sorted(gt-cls),extra=sorted(cls-gt)))
        x=rows[-1]
        print(f"{x['param']:14s} {mode:6s} outputs pred {x['op']} true {x['ot']} hit {x['oh']} | classes pred {x['cp']:2d} true {x['ct']:2d} hit {x['ch']:2d}" + (f"  missed {x['miss'][:8]} extra {x['extra'][:8]}" if verbose else ''))
json.dump(rows,open(sys.argv[1].replace('.json','_cmp.json'),'w'),indent=1)
