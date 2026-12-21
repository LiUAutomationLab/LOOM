import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
import sys,json,time,hashlib,copy; pass
from run import *
case=sys.argv[1]; out=sys.argv[2]; only=sys.argv[3].split(',') if len(sys.argv)>3 else None
c,_=catalog()
tmpl=[x for x in c['templates'] if x['source_path'].endswith('/'+case+'.mt')][0]
name=tmpl.get('qualified_class') or tmpl['mt_name']; m=method_class(c,name)
sig=m['method_signature']; types={r['name']:r['type'] for r in sig['value_inputs']}
def H(x): return hashlib.sha1(json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()[:12]
def ev(inp):
    rt=ComputeRuntime(c); t=time.time()
    try: res=plain(rt.call(m,{a:wrap(v,types[a]) for a,v in inp.items()},'preview'))
    except Exception as e: return None,None,str(e)[:300],time.time()-t,None
    rows={}
    for r in rt.trace: rows.setdefault(r['class'],[]).append((r['instance_path'],H(r.get('inputs'))))
    return {k:H(v) for k,v in res.items()},{k:H(sorted(v)) for k,v in rows.items()},None,time.time()-t,rt.trace
bo,bc,err,dt,tr=ev({}); nominal=tr[0]['inputs']
print('nominal',round(dt,1),'s',json.dumps({k:v for k,v in nominal.items() if not isinstance(v,(list,dict))}),flush=True)
ALT=json.loads(open('alts.json').read()).get(case,{})
results=[]
for p,v in nominal.items():
    if only and p not in only: continue
    if p in ALT: nv=ALT[p]
    elif isinstance(v,bool): nv=not v
    elif isinstance(v,(int,float)): nv=type(v)(v*1.1) if isinstance(v,float) else v+1
    else: continue
    o,cl,err,dt,_=ev({p:nv})
    if err: results.append({'param':p,'error':err}); print(p,'ERR',err[:150],flush=True); continue
    ch_out=sorted(k for k in bo if o.get(k)!=bo[k]); ch_cls=sorted(k for k in set(bc)|set(cl) if bc.get(k)!=cl.get(k))
    results.append({'param':p,'new':nv,'changed_outputs':ch_out,'changed_classes':ch_cls,'s':round(dt,1)})
    print(p,'->',nv if not isinstance(nv,(list,dict)) else '...','outputs',ch_out,'classes',len(ch_cls),'/',len(set(bc)|set(cl)),flush=True)
json.dump({'case':case,'class':name,'outputs':sorted(bo),'classes':sorted(bc),'nominal':nominal,'results':results},open(out,'w'),default=str,indent=1)
