"""Reviewed, source-preserving Standard Library structure migration.

Only source syntax/namespace routing is changed here. Modelling expressions are
copied from MT, never synthesized as Python geometry algorithms. The pre-migration
zip is regression data and is never loaded by Studio.
"""
from mtstudio.paths import REPO_ROOT
import argparse
import json
import re
from pathlib import Path
import textwrap

from mtstudio.language.kg2_methods import compile_catalog
from mtstudio.tooling.library_structure_inventory import inventory
from mtstudio.language.mt_composites import method_class
from mtstudio.language.mt_descriptor import parse_descriptor
from mtstudio.language.mt_source_document import mask, sections, statements, read_source, replace_section

ROOT=REPO_ROOT
SUMMARIES={
 'CountItems':'Count an ordered typed list without changing its items.',
 'AngleInput':'Expose a configurable angle value to a composition.',
 'BooleanInput':'Expose a configurable Boolean value to a composition.',
 'BooleanListInput':'Expose a configurable ordered Boolean list to a composition.',
 'LengthInput':'Expose a configurable length value to a composition.',
 'RatioInput':'Expose a configurable ratio value to a composition.',
 'RealInput':'Expose a configurable real value to a composition.',
 'And':'Return true when both Boolean inputs are true.',
 'Not':'Invert one Boolean input.',
 'Or':'Return true when either Boolean input is true.',
 'Xor':'Return true when exactly one Boolean input is true.',
 'AddReal':'Add two real values.',
 'DivideInteger':'Divide two integers and return a real quotient; reject a zero denominator.',
 'FractionAtIndex':'Divide an integer item by its shared integer context.',
 'MultiplyReal':'Multiply two real values.',
 'ScaleAngle':'Multiply an angle by a dimensionless factor.',
 'ScaleLength':'Multiply a length by a dimensionless factor.',
 'ScaleLengthItem':'Scale one real item by a shared length context.',
 'Sin':'Evaluate the sine of an angle, preserving explicit angle units.',
 'SinusoidalFactorItem':'Evaluate the shared sinusoidal factor for one fractional item.',
 'SubtractInteger':'Subtract the right integer from the left integer.',
 'BooleanListOutput':'Publish an ordered Boolean list without changing its values.',
 'BooleanOutput':'Publish a Boolean value without changing it.',
}


def code_replace(source, pattern, replacement):
    """Only replace code tokens; preserve strings and comments verbatim."""
    for match in reversed(list(re.finditer(pattern,mask(source)))):
        source=source[:match.start()]+replacement(match)+source[match.end():]
    return source


def body(text):
    return textwrap.dedent(text.strip('\r\n')).strip()


def block(name,parts):
    return name+' {\n'+textwrap.indent('\n'.join(body(p) for p in parts if p.strip()),'    ')+'\n  }'


def format_sections(source):
    """Indent changed structural sections; leave docs/configuration/annotations intact."""
    for section in reversed(sections(source)):
        if section['name'] not in {'descriptor','components','expressions','algorithm','primitive','contract','declarations'}:continue
        text=source[section['start']:section['end']];clean=mask(text);depth=0;lines=[]
        for index,(line,code) in enumerate(zip(text.splitlines(),clean.splitlines())):
            level=depth-(1 if code.lstrip().startswith('}') else 0)
            lines.append(('' if index==0 else '  '*(level+1))+line.strip() if code.strip() else line)
            depth+=code.count('{')-code.count('}')
        source=source[:section['start']]+'\n'.join(lines)+source[section['end']:]
    return '\n'.join(line.rstrip() for line in source.splitlines())+'\n'


def metadata(source,**values):
    row=next((s for s in sections(source) if s['name']=='descriptor'),None)
    text=row['body'] if row else ''
    for key,value in values.items():
        pattern=r'\b'+key+r'\s+[^;]+;'
        if re.search(pattern,mask(text)):text=code_replace(text,pattern,lambda m:f'{key} {value};')
        else:text+=' '+key+' '+value+';'
    if row:return replace_section(source,'descriptor',text.strip())
    opened=mask(source).find('{')
    return source[:opened+1]+'\n  descriptor { '+text.strip()+' }'+source[opened+1:]


def describe(source):
    natural=next((s['body'] for s in sections(source) if s['name']=='naturalLanguage'),'')
    if not re.search(r'\bsummary\b',mask(natural)):
        name=re.search(r'\bMT\s+(\w+)',mask(source))[1]
        if name in SUMMARIES:source=replace_section(source,'naturalLanguage','    summary '+json.dumps(SUMMARIES[name])+';')
    return source


def facade(source,signature):
    """Expose existing public parameters in configuration, including absence."""
    parameters={p['id']:p for p in parse_descriptor(source)['parameters']}
    config=next((s['body'] for s in sections(source) if s['name']=='configuration'),'')
    additions=[]
    for port in signature['value_inputs']:
        if port.get('source'):continue
        name=port['name']
        if name not in parameters:
            additions.append(f"parameter {port['type']} {name} "+('optional' if port.get('optional') else 'required')+';')
        # Preserve static/value and optional modifiers in methodSignature.
        section=next(s for s in sections(source) if s['name']=='methodSignature')
        text=section['body']
        pattern=r'\b((?:value|static)\s+[^;]+?\s+'+re.escape(name)+r'(?:\s+optional)?)\s*;'
        text=code_replace(text,pattern,lambda m:re.sub(r'\s+optional$','',m[1])+' source configuration.'+name+(' optional' if port.get('optional') else '')+';')
        source=source[:section['open']+1]+text+source[section['end']-1:]
    if additions:source=replace_section(source,'configuration',config.rstrip()+'\n    '+'\n    '.join(additions))
    return source


def remapper(definition,role,catalog):
    symbols={};primary={}
    for row in definition['body']:
        if 'id' not in row:continue
        target='algorithm' if role=='algorithm' else 'components' if row['kind']=='module' else 'expressions'
        symbols[row['id']]=target
        if row['kind']=='module':
            called=method_class(catalog,row['class'],definition.get('type_parameters',[]))
            outputs=called['method_signature']['outputs']
            if len(outputs)==1:primary[row['id']]=outputs[0]['name']
    objects={r['id'] for r in definition['objects'] if r.get('source_kind')!='method_output'}
    def remap(text):
        def replace(match):
            path=match[0].split('.');name=path[1];tail=path[2:]
            if name in objects:return '.'.join(['declarations',name,*tail])
            if name not in symbols:return match[0]
            if not tail and name in primary:tail=[primary[name]]
            return '.'.join([symbols[name],name,*tail])
        return code_replace(text,r'\b(?:geometryObjects|geometry|collections)\.[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*',replace)
    return remap,symbols


def split_module(text):
    clean=mask(text)
    match=re.search(r'\bmodule\s+([\w.]+(?:<[^{};]+>)?)\s+(\w+)\s*\{',clean)
    if not match:return None
    start=clean.index('{',match.start());end=clean.rfind('}')
    if end<start:raise ValueError('Malformed module body')
    prefix=text[:match.start()]
    declaration=prefix+f'module {match[1]} {match[2]};'
    bindings=[]
    for value in statements(text[start+1:end]):
        # Bindings retain literal units, arithmetic, comments and formatting.
        value=code_replace(value,r'\b([A-Za-z_]\w*)\s*(?==)',lambda m:match[2]+'.'+m[1]+' ')
        bindings.append(value)
    return declaration,bindings


def ordered(text):
    """Lower actual local declarations into component/expression syntax."""
    result=[]
    for statement in statements(text):
        clean=mask(statement).strip()
        module=split_module(statement) if clean.startswith('module ') else None
        if module:
            result.extend([block('components',[module[0]]),block('expressions',module[1])]);continue
        if clean.startswith(('for each ','if ')):
            # Rewrite nested statement bodies recursively, not record literals.
            original=mask(statement);offset=0;pieces=[]
            while True:
                start=original.find('{',offset)
                if start<0:pieces.append(statement[offset:]);break
                from mtstudio.language.mt_source_document import closing
                end=closing(original,start)
                pieces.append(statement[offset:start+1]+'\n'+textwrap.indent(ordered(statement[start+1:end]),'  ')+'\n')
                pieces.append('}');offset=end+1
            statement=''.join(pieces)
        result.append(statement.strip())
    return '\n'.join(result)


def convert(source,record,catalog):
    names={s['name'] for s in sections(source)}
    if not names & {'geometry','collections','geometryObjects','geometryMethods'}:return source
    if record['role'] in {'interface','declaration'}:
        role='Interface' if record['role']=='interface' or 'StructuralAttachmentInterface' in record['path'] else 'Declaration'
        new=metadata(source,role=role)
        if role=='Interface':
            for section in reversed(sections(new)):
                if section['name']=='engineering':
                    new=new[:section['start']]+'contract'+new[section['start']+len('engineering'):]
        replacements=[]
        for row in sections(new):
            if row['name']!='geometry':continue
            contents=[s for s in statements(row['body']) if not re.search(r'\bframe\s+CoordinateFrame\b',mask(s))]
            replacements.append((row['start'],row['end'],block('contract',contents) if any(mask(s).strip() for s in contents) else ''))
        for start,end,text in reversed(replacements):new=new[:start]+text+new[end:]
        return format_sections(describe(new))
    definition=parse_descriptor(source);role=record['role']
    from mtstudio.language.mt_descriptor import literal
    for frame in definition['frames']:
        values=frame['properties']
        if (literal(values.get('translation'),[0,0,0])!=[0,0,0] or literal(values.get('rotation'),[0,0,0,1])!=[0,0,0,1]
            or literal(values.get('scale'),[1,1,1])!=[1,1,1] or literal(values.get('parent')) is not None):
            raise ValueError('An authored nonidentity frame requires an explicit modelling migration: '+record['path'])
    source=facade(source,definition['method_signature'])
    source=metadata(source,**({'implementation':'Primitive'} if role=='primitive' else {'execution':'Ordered' if role=='algorithm' else 'Dataflow'}))
    remap,symbols=remapper(definition,role,catalog)
    chunks=[]
    for section in sections(source):
        if section['name'] in {'geometry','collections','geometryObjects','geometryMethods'}:
            chunks.extend(s for s in statements(section['body']) if not re.search(r'^\s*frame\s+CoordinateFrame\b',mask(s)))
    if role=='primitive':
        # Native result names are the signature. A legacy exposed output mapping
        # to an undeclared geometry object cannot be carried into a primitive.
        row=next(s for s in sections(source) if s['name']=='methodSignature')
        signature=code_replace(row['body'],r'\b(output\s+\w+\s+\w+)\s+source\s+(?:geometry|geometryObjects)\.[\w.]+',lambda m:m[1])
        source=source[:row['open']+1]+signature+source[row['end']-1:]
        contents=[s for s in chunks if mask(s).strip()]
        if not any(re.match(r'\s*arguments\b',mask(s)) for s in contents):
            from mtstudio.language.mt_runtime_support import INTRINSIC_ARGUMENTS
            routes=INTRINSIC_ARGUMENTS.get(record['operations'][0])
            if routes is None:raise ValueError('Missing reviewed intrinsic routes '+record['path'])
            contents.append(block('arguments',[f'{key} = {value};' for key,value in routes.items()]))
        replacement=block('primitive',contents)
    elif role=='algorithm':replacement=block('algorithm',[ordered(remap('\n'.join(chunks)))])
    else:
        declarations=[];calls=[];expressions=[]
        for text in chunks:
            clean=mask(text).strip()
            if not clean:expressions.append(text);continue
            if re.match(r'object\b',clean):declarations.append(remap(text));continue
            if clean.startswith('operation compositePointLine'):continue
            module=split_module(text) if clean.startswith('module ') else None
            if module:calls.append(module[0]);expressions.extend(module[1])
            else:expressions.append(text)
        pieces=[]
        if declarations:pieces.append(block('declarations',declarations))
        if calls:pieces.append(block('components',calls))
        pieces.append(block('expressions',[remap(x) for x in expressions]))
        replacement='\n  '.join(pieces)
    rows=[s for s in sections(source) if s['name'] in {'geometry','collections','geometryObjects','geometryMethods'}]
    for i,row in reversed(list(enumerate(rows))):source=source[:row['start']]+(replacement if i==0 else '')+source[row['end']:]
    if role!='primitive':
        # Signature and constraint references outside the body need the same routes.
        source=remap(source)
        if definition['objects'] and any(r.get('source_kind')!='method_output' for r in definition['objects']):
            for obj in definition['objects']:
                if obj.get('source_kind')=='method_output':continue
                source=code_replace(source,r'\boutput\s+'+obj['type']+r'\s+'+obj['id']+r'\s*;',
                                    lambda m:f"output {obj['type']} {obj['id']} source declarations.{obj['id']};")
        # Saved pins are presentation only, but their IDs contain old namespaces.
        from mtstudio.language.mt_diagram_annotations import _diagram, PLACE
        _,diagram=_diagram(source)
        if diagram:
            def position(match):
                key=json.loads(match[1]) if match[1].startswith('"') else match[1]
                for old in ('geometry','collections'):
                    if role=='algorithm' and key.startswith('body:'+old+'.'):
                        key='body:algorithm.'+key[len('body:'+old+'.'):]
                    for name,target in symbols.items():
                        prefix='body:'+old+'.'+name
                        if key==prefix or key.startswith(prefix+'/'):key='body:'+target+'.'+key[len('body:'+old+'.'):]
                return 'place '+json.dumps(key)+' x '+match[2]+' y '+match[3]+';'
            source=source.replace(diagram,PLACE.sub(position,diagram),1)
    return format_sections(describe(source))


def migrate(root,apply=False):
    root=Path(root);report=inventory(root);catalog=compile_catalog(root)
    if report['catalogue_problems']:raise ValueError('Repair the existing catalogue before migration: '+str(report['catalogue_problems']))
    changes={};roles={r['path']:r for r in report['files'] if r['library']=='standard'}
    for batch in report['standard_batches']:
        for relative in batch['files']:
            path=root/relative
            if not path.resolve().is_relative_to((root/'Standard Library').resolve()):raise ValueError('Standard Library path escapes its root')
            before=read_source(path);after=convert(before,roles[relative],catalog)
            if before!=after:changes[relative]=after
    # Validate the entire prospective catalogue before writing the first file.
    prospective=compile_catalog(root,source_overrides=changes)
    if prospective['problems']:raise ValueError(json.dumps(prospective['problems'],indent=2))
    for relative,source in changes.items():parse_descriptor(source)
    from mtstudio.language.mt_iteration import validate_iterations
    for method in list(prospective['methods']):
        if method.get('mt_body') is not None and not method.get('composite'):
            try:validate_iterations(method,prospective)
            except ValueError as exc:raise ValueError(method['source_path']+': '+str(exc)) from exc
    if apply:
        for relative,source in changes.items():
            with (root/relative).open('w',encoding='utf8',newline='') as out:out.write(source)
    return changes


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true')
    args=parser.parse_args();changes=migrate(ROOT/'model_library',args.apply)
    print(json.dumps({'changed':len(changes),'applied':args.apply,'files':list(changes)},indent=2))
