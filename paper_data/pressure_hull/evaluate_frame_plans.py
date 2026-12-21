import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
import sys,time,json,re; from run import catalog as _cat, evaluate as _ev
def catalog(): return _cat()[0]
def evaluate(c,name,**inp): return _ev(c,name,**inp)
c=catalog(); res={}
for n,pre in [('SubmarineHull','frames'),('SubmarineHullFramesB','each_i'),('SubmarineHullFramesC','each_i')]:
    t=time.time(); r,tr=evaluate(c,'SubmarineHull.'+n); dt=time.time()-t
    fr=r['frames']; allc=all(s.get('closed') and s.get('valid') for v in r.values() for s in (v if isinstance(v,list) else [v]))
    cls=sorted(set((e.get('qualified_class') or e['class']) for e in tr if re.match(r'^preview\.(%s)'%pre,e['instance_path'])))
    res[n]=dict(eval_s=round(dt),counts={k:(len(v) if isinstance(v,list) else 1) for k,v in r.items()},all_closed=allc,frames_vol=round(sum(s['volume'] for s in fr),4),vols=[round(s['volume'],5) for s in fr],classes=cls)
    print(n,res[n]['eval_s'],res[n]['counts'],allc,res[n]['frames_vol'],cls,flush=True)
a=res['SubmarineHull']['vols']; 
for n in ['SubmarineHullFramesB','SubmarineHullFramesC']:
    b=res[n]['vols']; print(n,'max per-frame rel diff vs A',max(abs(x-y)/x for x,y in zip(a,b)))
json.dump(res,open(pathlib.Path(__file__).resolve().parent/'frame_plans.json','w'),indent=1)
