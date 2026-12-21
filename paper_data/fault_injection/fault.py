import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
import sys,json,time,copy,re; pass
from run import *
case=sys.argv[1]; out=sys.argv[2]
c,_=catalog()
tmpl=[x for x in c['templates'] if x['source_path'].endswith('/'+case+'.mt')][0]
name=tmpl.get('qualified_class') or tmpl['mt_name']; m=method_class(c,name)
sig=m['method_signature']; types={r['name']:r['type'] for r in sig['value_inputs']}
def solids(x):
    if isinstance(x,dict):
        if 'closed' in x and 'volume' in x: return [x]
        return [s for v in x.values() for s in solids(v)]
    if isinstance(x,list): return [s for v in x for s in solids(v)]
    return []
def ev(inp):
    rt=ComputeRuntime(c); t=time.time()
    try:
        res=plain(rt.call(m,{a:wrap(v,types[a]) for a,v in inp.items()},'preview'))
        ss=solids(res); bad=[s for s in ss if not s.get('closed') or not s.get('volume',0)>0]
        return ('accepted, valid geometry' if ss and not bad else f'accepted, invalid geometry ({len(bad)}/{len(ss)})'),None,rt.trace,time.time()-t
    except Exception as e:
        return 'error',str(e),rt.trace,time.time()-t
rt=ComputeRuntime(c); rt.call(m,{},'preview'); nominal=rt.trace[0]['inputs']
F='Geometry.Fixtures.Factories.'
inj=[]
if case in('FloorFixture','RailFixture'):
    for p,v in nominal.items():
        if isinstance(v,float):
            for f in (0,0.25,0.5,2,4,-1): inj.append((f'{p} x{f}',p,v*f))
    inj+= [('clamp factory as locator','locatorMethod',F+'SwingClampFactory'),('locator factory as clamp','clampMethod',F+'PinLocatorUnitFactory'),
           ('support factory as clamp','clampMethod',F+'SupportUnitFactory'),('unknown class as locator','locatorMethod',F+'NoSuchFactory')]
if case=='ModularIndustrialRobot':
    J=nominal['joints']
    def jset(i,**kw): return [dict(j,**kw) if k==i else j for k,j in enumerate(J)]
    inj+=[('axisCount 0','axisCount',0),('axisCount 3','axisCount',3),('axisCount 8','axisCount',8)]
    for p in ('wall','clearance'):
        for f in (0,0.25,4,-1): inj.append((f'{p} x{f}',p,nominal[p]*f))
    for f in (0,0.25,4,-1): inj.append((f'joint length x{f}','joints',jset(1,length=J[1]['length']*f)))
    inj+=[('joint angle 200 deg','joints',jset(1,angle=3.49)),('joint angle 400 deg','joints',jset(1,angle=6.98)),
          ('link class as actuator','joints',jset(2,actuator='Geometry.Robotics.Links.StraightHollowLink')),
          ('actuator class as link','joints',jset(2,link='Geometry.Robotics.Vendors.HarmonicDrive.FHA25C')),
          ('unknown actuator','joints',jset(2,actuator='Geometry.Robotics.Vendors.HarmonicDrive.NoSuch'))]
res=[]
lo,hi=(int(sys.argv[3]),int(sys.argv[4])) if len(sys.argv)>4 else (0,len(inj))
inj=inj[lo:hi]
for label,p,v in inj:
    outc,err,tr,dt=ev({p:v})
    rec={'label':label,'outcome':outc,'s':round(dt,2)}
    if err:
        chain=re.findall(r'((?:User|Standard) Library/[^:]+\.mt):(\d+)',err)
        rec['chain']=[f'{a.split("/")[-1]}:{b}' for a,b in chain]
        rec['where']=('low-level' if chain and chain[-1][0].startswith('Standard') else 'case') if chain else 'untraced'
        rec['stage']=('declared check' if 'check failed' in err else 'domain' if 'domain' in err.lower() else 'class resolution' if re.search(r'Unavailable|ambiguous',err) else 'type/interface' if re.search(r'type|interface|expects|not a|unknown|not found|resolve|Unavailable|ambiguous',err,re.I) else 'kernel' if re.search(r'solid|Boolean|BRep|shape|loft|surface|Sweep|retain|OCC|geometry',err,re.I) else 'other')
        rec['msg']=err[-220:]
    res.append(rec); print(json.dumps(rec)[:330],flush=True)
json.dump(res,open(out,'w'),indent=1)
