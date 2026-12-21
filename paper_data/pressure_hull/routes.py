import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
from paths import INDEX
import sqlite3,re,json,collections
S=sqlite3.connect(str(INDEX/'standard.db')); U=sqlite3.connect(str(INDEX/'user.db'))
for c in (S,U): c.row_factory=sqlite3.Row
def classes():
    for con,lay in ((S,'library'),(U,'case')):
        for r in con.execute("select project_id,qualified_name,current_revision_id,source_path from mt_class where active=1"):
            yield con,lay,dict(r)
C=list(classes())
def els(con,cls,kinds):
    q="select * from mt_element where project_id=? and revision_id=? and kind in (%s)"%','.join('?'*len(kinds))
    return [dict(r) for r in con.execute(q,(cls['project_id'],cls['current_revision_id'],*kinds))]
out={}
# R1 interface implementers
R1=collections.defaultdict(list)
for con,lay,c in C:
    for e in els(con,c,['ImplementedInterface']):
        if e['construction_name'] in ('Geometry.Interfaces.StationBodyConstructor','Geometry.Interfaces.BodySectionConstructor','Geometry.Interfaces.FuselageConstructor'):
            R1[e['construction_name'].split('.')[-1]].append((c['qualified_name'],lay))
out['R1']=R1
# R2 slots accepting those interfaces
R2=collections.defaultdict(list)
for con,lay,c in C:
    for e in els(con,c,['SlotInterface']):
        if e['construction_name'] in ('Geometry.Interfaces.StationBodyConstructor','Geometry.Interfaces.FuselageConstructor','Geometry.Interfaces.BodySectionConstructor'):
            R2[e['construction_name'].split('.')[-1]].append((c['qualified_name'],e['symbol_path'],lay))
out['R2']=R2
# R3 consumers: in classes that hold a fuselage slot, which modules take its outputs
R3=set()
for con,lay,c in C:
    E={e['element_id']:e for e in els(con,c,['Module'])}
    fus=[i for i,e in E.items() if e['symbol_path'].endswith('.fuselage') or e['symbol_path']=='algorithm.fuselage']
    rep=[dict(r) for r in con.execute("select * from mt_element where project_id=? and revision_id=? and symbol_path like 'replaceable.%'",(c['project_id'],c['current_revision_id']))]
    for b in con.execute("select * from mt_binding where project_id=? and revision_id=? and kind in ('Assignment','Dependency')",(c['project_id'],c['current_revision_id'])):
        ex=b['expression_text'] or ''
        if re.match(r'^\[?fuselage\.(solid|innerSolid|stringerPaths|frameRange)',ex) or 'fuselage.stringerPaths' in ex or 'fuselage.solid' in ex:
            t=E.get(b['target_element_id'])
            if t: R3.add((c['qualified_name'],t['symbol_path'],t['construction_name'],b['target_slot'],ex[:40]))
out['R3']=sorted(R3)
# R4 inheritance from library classes
R4=[]
for con,lay,c in C:
    for e in els(con,c,['BaseClass']):
        R4.append((c['qualified_name'],e['construction_name'],lay))
out['R4']=[r for r in R4 if r[1].startswith('Geometry.')]
# R5 port compatibility: classes with inputs Solid + Plane / PlanarFrame
R5=[]
for con,lay,c in C:
    ports=els(con,c,['Port']); types={p['mt_type'] for p in ports if p['direction'] in (None,'Input') or True}
    ins=[(p['display_name'],p['mt_type'],p['direction']) for p in ports]
    it={t for n,t,dr in ins if dr!='Output'}; ot={t for n,t,dr in ins if dr=='Output'}
    if 'Solid' in it and ({'Plane','PlanarFrame'} & it) and 'Solid' in ot: R5.append((c['qualified_name'],lay,sorted(it)))
out['R5']=R5
# R6 concepts + summary keywords
R6c=[];R6s=[]
for con,lay,c in C:
    for e in els(con,c,['Concept']):
        if 'StructuralMember' in (e['expression_text'] or e['display_name'] or '') or 'StructuralFrame' in (e['expression_text'] or ''): R6c.append((c['qualified_name'],lay))
    for e in els(con,c,['Field']):
        if e['display_name']=='summary' and re.search(r'\b(ring|frames?|bulkhead|hull|annular|stiffen\w*|stringers?|longitudinal)\b',e['expression_text'] or e['value_text'] or '',re.I): R6s.append((c['qualified_name'],lay))
out['R6c']=sorted(set(R6c)); out['R6s']=sorted(set(R6s))
# baseline text search
hits=[]
for con,lay,c in C:
    src=con.execute("select source_text from mt_revision where project_id=? and revision_id=?",(c['project_id'],c['current_revision_id'])).fetchone()[0]
    if re.search(r'submarine|\bhull\b',src,re.I): hits.append(c['qualified_name'])
out['text']=hits
json.dump(out,open(pathlib.Path(__file__).resolve().parent/'routes.json','w'),indent=1,default=list)
for k,v in out.items():
    print('==',k); print(json.dumps(v,default=list)[:1500])
