import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
from paths import INDEX
import sqlite3,collections,json,sys
S=sqlite3.connect(str(INDEX/'standard.db'));U=sqlite3.connect(str(INDEX/'user.db'))
def classes(con,pid):
    return {q:(pid,rev,sp) for q,rev,sp in con.execute("select qualified_name,current_revision_id,source_path from mt_class where active=1 and project_id=?",(pid,))}
STD=classes(S,'standard')
REFK=('Module','BaseClass','DefaultClass','ImplementedInterface','SlotInterface')
def refs(con,pid,rev):
    out=set()
    for k,cn,mt,dn in con.execute("select kind,construction_name,mt_type,display_name from mt_element where project_id=? and revision_id=? and kind in (%s)"%','.join('?'*len(REFK)),(pid,rev,*REFK)):
        for x in (cn,mt,dn):
            if x and '.' in x: out.add(x.strip())
    return out
FACT={'Parameter':'parameters','Constraint':'checks','Port':'typed ports','ImplementedInterface':'implements','SlotInterface':'slots','Interface':'interfaces','InterfaceField':'interface fields','BaseClass':'extends','DefaultClass':'default classes','Module':'modules'}
def run(pid):
    P=classes(U,pid); seen={};stack=[(q,'case') for q in P]
    while stack:
        q,layer=stack.pop()
        if q in seen: continue
        if q in P: con,(p,rev,sp)=U,P[q]; lay='case'
        elif q in STD: con,(p,rev,sp)=S,STD[q]; lay='low'
        else: continue
        seen[q]=(lay,con,p,rev,sp)
        for r in refs(con,p,rev): stack.append((r,lay))
    cnt={'case':collections.Counter(),'low':collections.Counter()}; ncls=collections.Counter(); lines=collections.Counter()
    for q,(lay,con,p,rev,sp) in seen.items():
        ncls[lay]+=1
        src=con.execute("select source_text from mt_revision where project_id=? and revision_id=?",(p,rev)).fetchone()[0]
        lines[lay]+=sum(1 for l in src.splitlines() if l.strip())
        for k,n in con.execute("select kind,count(*) from mt_element where project_id=? and revision_id=? group by kind",(p,rev)): 
            if k in FACT: cnt[lay][FACT[k]]+=n
        cnt[lay]['parameters with domain']+=con.execute("select count(*) from mt_element where project_id=? and revision_id=? and kind='Parameter' and minimum is not null and maximum is not null",(p,rev)).fetchone()[0]
    return seen,ncls,lines,cnt
if __name__=='__main__':
    for pid in sys.argv[1:]:
        seen,ncls,lines,cnt=run(pid)
        print('###',pid.split('__')[0],'classes',dict(ncls),'lines',dict(lines))
        for f in ['parameters','parameters with domain','checks','typed ports','interfaces','implements','slots','default classes','extends','modules']:
            a,b=cnt['case'][f],cnt['low'][f]; print(f'  {f:24s} case {a:5d}  low-level {b:5d}  low share {100*b/max(a+b,1):5.1f}%')
