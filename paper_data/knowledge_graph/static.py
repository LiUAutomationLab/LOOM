import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
import sqlite3,json,sys,functools
from paths import INDEX
K=str(INDEX)+'/'
S=sqlite3.connect(K+'standard.db');U=sqlite3.connect(K+'user.db')
for c in (S,U): c.row_factory=sqlite3.Row
FLOW={'Dependency','Assignment','OutputSource','OrderedAppend','AppendTarget','OrderedIteration','ConditionalTest','Computation','OrderedProjection','Membership','BoundContext','InterfaceMapping','ObjectMapping','ParameterSource'}
class Lib:
    def __init__(s,pid):
        s.pid=pid; s.map={}
        for q,rev in S.execute("select qualified_name,current_revision_id from mt_class where active=1 and project_id='standard'"): s.map[q]=(S,'standard',rev,'low')
        for q,rev in U.execute("select qualified_name,current_revision_id from mt_class where active=1 and project_id=?",(pid,)): s.map[q]=(U,pid,rev,'case')
        s.cache={}
    def info(s,q):
        if q in s.cache: return s.cache[q]
        con,p,rev,lay=s.map[q]
        el={r['element_id']:dict(r) for r in con.execute("select * from mt_element where project_id=? and revision_id=?",(p,rev))}
        bd=[dict(r) for r in con.execute("select * from mt_binding where project_id=? and revision_id=?",(p,rev)) if r['kind'] in FLOW]
        sym={e['symbol_path']:i for i,e in el.items()}
        import re
        for b in list(bd):
            ex=b['expression_text'] or ''
            if b['kind']=='Computation' and 'invoke(' in ex and b['target_element_id'] in el:
                tp=el[b['target_element_id']]['symbol_path'].split('.')
                for nm in set(re.findall(r'\b([A-Za-z_]\w*)\b',ex))-{'invoke','inputs'}:
                    for k in range(len(tp)-1,0,-1):
                        cand='.'.join(tp[:k])+'.'+nm
                        if cand in sym and sym[cand]!=b['target_element_id']:
                            bd.append({'kind':'Dependency','source_element_id':sym[cand],'source_path':None,'target_element_id':b['target_element_id'],'target_slot':'expression','expression_text':nm}); s.synth=getattr(s,'synth',0)+1; break
        s.cache[q]=(el,bd,sym,lay); return s.cache[q]
def analyze(lib,q,tin,mode,stack=()):
    """tin: set of input names or 'ALL'. returns (outputs set, classes set, unresolved count)"""
    if q not in lib.map: return 'ALL',{q},1
    el,bd,sym,lay=lib.info(q)
    if mode=='masked' and lay=='low': return 'ALL',{q},0
    if q in stack: return 'ALL',{q},0
    classes={q}; unres=0
    T=set(); mports={}; minp={}; done={}
    params={e['symbol_path'].split('.',1)[1]:i for i,e in el.items() if e['kind']=='Parameter'}
    for n,i in params.items():
        if tin=='ALL' or n in tin: T.add(i)
    methodp={i:e['construction_name'] for i,e in el.items() if e['kind']=='Parameter' and (e['mt_type'] or '').startswith('Method<')}
    invokes={}
    for b in bd:
        if b['source_element_id'] in methodp and b['target_element_id']: invokes.setdefault(b['target_element_id'],set()).add(methodp[b['source_element_id']])
        sp=b['source_path'] or ''
        if sp.startswith('inputs.') and b['target_element_id']:
            nm=sp.split('.')[1].split('[')[0]
            if params.get(nm) in methodp: invokes.setdefault(b['target_element_id'],set()).add(methodp[params[nm]])
    children={}
    for i,e in el.items():
        if e['parent_element_id']: children.setdefault(e['parent_element_id'],[]).append(i)
    def desc(i):
        out=[]; st=[i]
        while st:
            x=st.pop(); out+=children.get(x,[]); st+=children.get(x,[])
        return out
    changed=True
    while changed:
        changed=False
        for b in bd:
            s,t=b['source_element_id'],b['target_element_id']
            if not t: continue
            sp=b['source_path'] or ''
            if sp.startswith('inputs.'):
                nm=sp.split('.')[1].split('[')[0]
                act= params.get(nm) in T
            elif not s or s==t: continue
            elif (el.get(s) or {}).get('kind')=='Module':
                se=el[s]
                pt=mports.get(s,set()); act= pt=='ALL' or ((b['source_path'].split('.')[0].split('[')[0] in pt) if b['source_path'] else bool(pt))
            else: act= s in T
            if not act: continue
            te=el.get(t)
            if te and te['kind']=='Module':
                cur=minp.setdefault(t,set())
                if cur!='ALL' and b['target_slot'] not in cur: cur.add(b['target_slot']); changed=True
            elif t not in T: T.add(t); changed=True
        for b in bd:
            if b['kind']=='AppendTarget' and b['target_element_id'] in T and b['source_element_id'] and b['source_element_id'] not in T:
                T.add(b['source_element_id']); changed=True
        for i in list(T):
            e=el[i]
            if e['kind'] in ('Loop','Conditional','ConditionalBranch','LoopVariable'):
                for d in desc(i):
                    de=el[d]
                    if de['kind']=='Module':
                        if minp.get(d)!='ALL': minp[d]='ALL'; changed=True
                    elif d not in T: T.add(d); changed=True
        for m,slots in list(minp.items()):
            key=(frozenset(slots) if slots!='ALL' else 'ALL')
            if done.get(m)==key: continue
            done[m]=key
            cn=el[m]['construction_name']
            o,cl,u=analyze(lib,cn,set(slots) if slots!='ALL' else 'ALL',mode,stack+(q,)); classes|=cl; unres+=u
            old=mports.get(m,set())
            if o!=old: mports[m]=o; changed=True
        for i,ks in invokes.items():
            if i in T and ('inv',i) not in done:
                done[('inv',i)]=1
                for kq in ks:
                    o,cl,u=analyze(lib,kq,'ALL',mode,stack+(q,)); classes|=cl; unres+=u
    outs=set()
    if any(e['kind']=='Operation' for e in el.values()) and (tin=='ALL' or any(params.get(n) in T for n in tin)):
        return 'ALL',classes,unres
    for b in bd:
        if b['kind']=='OutputSource':
            s=b['source_element_id']; se=el.get(s)
            act=(se and se['kind']=='Module' and (mports.get(s)=='ALL' or b['source_path'] in mports.get(s,set()))) or s in T
            if act: outs.add(el[b['target_element_id']]['symbol_path'].split('.',1)[1])
    return outs,classes,unres
def predict(pid,top,param,mode,newclass=None):
    lib=Lib(pid); o,cl,u=analyze(lib,top,{param},mode)
    if newclass:
        o2,cl2,u2=analyze(lib,newclass,'ALL',mode); cl|=cl2
    return o,cl,u
