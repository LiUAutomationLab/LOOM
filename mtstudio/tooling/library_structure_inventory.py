"""Read-only MT structure inventory and dependency-first migration batches.

Catalogue support is a declaration, not a successful geometry evaluation. The
inventory never rewrites or executes an MT, including user-authored projects.
"""
from mtstudio.paths import REPO_ROOT
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from mtstudio.language.kg2_methods import compile_catalog
from mtstudio.language.mt_descriptor import parse_descriptor, qualified_name
from mtstudio.language.mt_source_document import read_source, sections
from mtstudio.language.mt_types import split_type
from mtstudio.language.path_scope import mt_files


def walk(value):
    if isinstance(value, list):
        for child in value: yield from walk(child)
    elif isinstance(value, dict):
        yield value
        for child in value.values(): yield from walk(child)


def dependency_batches(rows):
    """Return dependency-first SCC batches, retaining cycles as explicit groups."""
    links={row['path']:set(row['dependencies']) for row in rows}
    links={key:values & links.keys() for key,values in links.items()}
    index=0; stack=[]; pending=set(); indices={}; low={}; groups=[]
    def visit(key):
        nonlocal index
        indices[key]=low[key]=index;index+=1;stack.append(key);pending.add(key)
        for child in sorted(links[key]):
            if child not in indices:visit(child);low[key]=min(low[key],low[child])
            elif child in pending:low[key]=min(low[key],indices[child])
        if low[key]==indices[key]:
            group=[]
            while True:
                child=stack.pop();pending.remove(child);group.append(child)
                if child==key:break
            groups.append(sorted(group))
    for key in sorted(links):
        if key not in indices:visit(key)
    # Tarjan emits dependencies before consumers for this edge direction.
    return [{'files':group,'cycle':len(group)>1 or group[0] in links[group[0]]} for group in groups]


def _kind(node):
    """A node's own kind tag. A binding to an input that is itself named `kind` (x.kind = inputs.kind) parses to a
    dict under the same key, which is not a tag."""
    kind=node.get('kind')
    return kind if isinstance(kind,str) else None


def inventory(root):
    root=Path(root).resolve();catalog=compile_catalog(root)
    records={row['source_path']:row for row in catalog['templates']}
    paths=sorted(mt_files(root))
    classes={qualified_name(root,path):path.relative_to(root).as_posix() for path in paths}
    rows=[]
    for path in paths:
        relative=path.relative_to(root).as_posix();source=read_source(path)
        record=records.get(relative,{})
        methods=record.get('methods',[]); names=[];diagnostics=[]
        try:names=[s['name'] for s in sections(source)]
        except ValueError as exc:diagnostics.append(str(exc))
        parsed={}
        try:parsed=parse_descriptor(source)
        except ValueError as exc:
            if methods:diagnostics.append(str(exc))
        body=parsed.get('body',[])
        statements=list(walk(body)); calls=[n for n in walk(parsed) if _kind(n) in {'module','map'} or 'class' in n and 'id' in n]
        ordered=any(_kind(n) in {'forEach','if','append','map'} for n in statements)
        operations=[m['operation'] for m in methods]
        primitive=any(op not in {'mtCompute','compositePointLine','composite'} for op in operations)
        if not methods:role='interface' if parsed.get('interfaces') or 'interface' in names else 'declaration'
        elif primitive:role='primitive'
        elif ordered:role='algorithm'
        elif calls or any(m.get('composite') for m in methods):role='composition'
        else:role='expression'
        form=('canonical' if {'components','expressions','algorithm','primitive','contract'} & set(names) or parsed.get('metadata',{}).get('role')=='Declaration'
              else 'legacy-split' if {'geometryObjects','geometryMethods'} & set(names)
              else 'legacy-domain' if {'geometry','collections'} & set(names) else 'declaration')
        dependencies=set();unresolved=set()
        for call in calls:
            class_name=call.get('class')
            if not class_name:continue
            base,_=split_type(class_name)
            if base in classes:dependencies.add(classes[base])
            else:unresolved.add(class_name)
        # Method-valued defaults are static dependencies; caller-selected Methods
        # remain dynamic rather than being guessed from the example's name.
        for parameter in parsed.get('parameters',[]):
            default=parameter.get('default')
            if parameter['type'].startswith('Method<') and default and default.get('kind')=='ref':
                target='.'.join(default['path'])
                if target in classes:dependencies.add(classes[target])
                else:unresolved.add(target)
        signature=record.get('method_signature') or {}
        parameters={p['id']:p for p in parsed.get('parameters',[])}
        ports=[*signature.get('geometry_inputs',[]),*signature.get('value_inputs',[])]
        issues=[]
        if methods and not signature:issues.append('missing explicit signature')
        for port in signature.get('value_inputs',[]):
            src=port.get('source') or ''
            if not src.startswith('configuration.') or src.split('.',1)[1] not in parameters:
                issues.append('input not configured: '+port['name'])
        if role in {'algorithm','expression','composition'}:
            for output in signature.get('outputs',[]):
                if not output.get('source'):issues.append('output lacks source: '+output['name'])
        if form.startswith('legacy'):issues.append('legacy body sections')
        if parsed.get('frames') and not parsed.get('objects'):issues.append('identity-frame declaration to review')
        if role=='primitive' and not parsed.get('arguments'):issues.append('primitive lacks explicit argument routing')
        if any(m.get('generic') for m in methods):issues.append('compatibility specialization protocol')
        if any(m.get('parameter_input') for m in methods):issues.append('ParameterInput editor role; preserve metadata')
        if len(body)==1 and body[0]['kind']=='let' and body[0]['expression'].get('kind')=='ref' and body[0]['expression']['path'][0]=='inputs':
            issues.append('pass-through adapter; review authoring role before removing')
        if any(n.get('kind')=='map' for n in statements):issues.append('legacy map keyword')
        if any(n.get('name')=='invoke' for n in statements):issues.append('dynamic typed Method invocation')
        supports=sorted({m.get('runtime_support',{}).get('status','unknown') for m in methods})
        target={'expression':'algorithm','composition':'components + algorithm','algorithm':'algorithm',
                'primitive':'algorithm (explicit backend operation)','interface':'interface contract','declaration':'retain domain declarations'}[role]
        scalar_intrinsics={'addReal','multiplyReal','subtractInteger','divideInteger','scaleAngle','sine','scaleLength'}
        if operations and set(operations)<=scalar_intrinsics:
            target='algorithm (verify scalar semantics)'
            issues.append('scalar intrinsic can be reviewed for MT expression implementation')
        if any(op == 'collectionCount' for op in operations):
            target='compatibility adapter review; do not bulk-convert'
        rows.append({'path':relative,'class':qualified_name(root,path),'source_hash':hashlib.sha256(source.encode()).hexdigest(),
            'library':'standard' if relative.startswith('Standard Library/') else 'user',
            'role':role,'form':form,'sections':names,'target':target,'operations':operations,
            'declared_support':supports,'dependencies':sorted(dependencies),'unresolved_dependencies':sorted(unresolved),
            'inputs':[{'name':p['name'],'type':p['type'],'source':p.get('source')} for p in ports],
            'outputs':signature.get('outputs',[]),'issues':sorted(set(issues)),'diagnostics':diagnostics})
    standard=[row for row in rows if row['library']=='standard']
    return {'version':1,'support_evidence':'Catalogue declarations only; successful execution must be proved separately.',
        'catalogue_problems':catalog['problems'],'counts':{'all':len(rows),'standard':len(standard),'user':len(rows)-len(standard)},
        'standard_roles':dict(sorted(Counter(row['role'] for row in standard).items())),
        'standard_forms':dict(sorted(Counter(row['form'] for row in standard).items())),
        'standard_batches':dependency_batches(standard),'files':rows}


def markdown(report):
    count=report['counts']
    lines=['# MT library structure inventory','',
        'Generated by `library_structure_inventory.py`. This is a read-only saved-source inventory; catalogue support does not prove geometry execution.','',
        f"Files: {count['all']} total; {count['standard']} Standard Library; {count['user']} User Library.",'',
        'Standard Library roles: '+', '.join(f'{k}: {v}' for k,v in report['standard_roles'].items())+'.','',
        'Standard Library source forms: '+', '.join(f'{k}: {v}' for k,v in report['standard_forms'].items())+'.','',
        '## Standard Library migration inventory','',
        '| File | Role | Current form | Target | Declared support | Dependencies | Review flags |',
        '|---|---|---|---|---|---|---|']
    for row in report['files']:
        if row['library']!='standard':continue
        link='[{}](<../../model_library/{}>)'.format(row['class'],row['path'])
        lines.append('| '+' | '.join([link,row['role'],row['form'],row['target'],', '.join(row['declared_support']) or 'declaration',
            ', '.join(Path(p).stem for p in row['dependencies']) or '—','; '.join(row['issues']+row['diagnostics']) or '—'])+' |')
    lines+=['','## Dependency-first Standard Library batches','',
        'Each batch follows its dependencies. A cycle is kept together and must be reviewed; no member is silently dropped.','']
    for index,batch in enumerate(report['standard_batches'],1):
        lines.append(f"{index}. "+('**Cycle:** ' if batch['cycle'] else '')+', '.join(batch['files']))
    lines+=['','## User Library impact','',
        'Active B1–B5 projects have a separate complete migration audit in docs/benchmarks/ACTIVE_BENCHMARK_MIGRATION.md. SaddleRoof is an application demonstration described in docs/history/SADDLE_ROOF_IMPLEMENTATION.md. Archived consumers retain compatibility syntax; preserve paused projects.','',
        '| File | Role | Current form | Dependencies |','|---|---|---|---|']
    for row in report['files']:
        if row['library']=='user':lines.append('| '+' | '.join([row['path'],row['role'],row['form'],', '.join(row['dependencies']) or '—'])+' |')
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=REPO_ROOT/'model_library')
    parser.add_argument('--json',type=Path,default=REPO_ROOT/'docs'/'architecture'/'MT_LIBRARY_STRUCTURE_INVENTORY.json')
    parser.add_argument('--markdown',type=Path,default=REPO_ROOT/'docs'/'architecture'/'MT_LIBRARY_STRUCTURE_INVENTORY.md')
    args=parser.parse_args();report=inventory(args.root)
    args.json.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    args.markdown.write_text(markdown(report),encoding='utf8')
    print(json.dumps({key:report[key] for key in ['counts','standard_roles','standard_forms','catalogue_problems']}))
