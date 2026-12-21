import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
# variant: perturbations given as JSON list of [label, param, newvalue-spec]
import sys,json,time,hashlib,copy; pass
from run import *
case=sys.argv[1]; out=sys.argv[2]; spec=json.loads(sys.argv[3])
c,_=catalog()
tmpl=[x for x in c['templates'] if x['source_path'].endswith('/'+case+'.mt')][0]
name=tmpl.get('qualified_class') or tmpl['mt_name']; m=method_class(c,name)
sig=m['method_signature']; types={r['name']:r['type'] for r in sig['value_inputs']}
def H(x): return hashlib.sha1(json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()[:12]
def ev(inp):
    rt=ComputeRuntime(c); t=time.time()
    try: res=plain(rt.call(m,{a:wrap(v,types[a]) for a,v in inp.items()},'preview'))
    except Exception as e: return None,None,str(e)[:300],time.time()-t,rt.trace
    rows={}
    for r in rt.trace: rows.setdefault(r['class'],[]).append((r['instance_path'],H(r.get('inputs'))))
    return {k:H(v) for k,v in res.items()},{k:H(sorted(v)) for k,v in rows.items()},None,time.time()-t,rt.trace
bo,bc,err,dt,tr=ev({}); nominal=tr[0]['inputs']
print('nominal',round(dt,1),'s',err,json.dumps({k:(v if not isinstance(v,(list,dict)) else f'[{len(v)}]') for k,v in nominal.items()}),flush=True)
if spec=='show': print(json.dumps(nominal)[:1500]); sys.exit()
results=[]
for label,p,expr in spec:
    v=copy.deepcopy(nominal[p]); nv=eval(expr,{'v':v,'copy':copy})
    o,cl,err,dt,_=ev({p:nv})
    if err: results.append({'label':label,'param':p,'error':err}); print(label,'ERR',err[:200],flush=True); continue
    ch_out=sorted(k for k in bo if o.get(k)!=bo[k]); ch_cls=sorted(k for k in set(bc)|set(cl) if bc.get(k)!=cl.get(k))
    results.append({'label':label,'param':p,'new':nv if not isinstance(nv,(list,dict)) else None,'changed_outputs':ch_out,'changed_classes':ch_cls,'s':round(dt,1)})
    print(label,'outputs',ch_out,'classes',len(ch_cls),'/',len(set(bc)|set(cl)),round(dt,1),'s',flush=True)
json.dump({'case':case,'class':name,'outputs':sorted(bo),'classes':sorted(bc),'nominal':nominal,'results':results},open(out,'w'),default=str,indent=1)
