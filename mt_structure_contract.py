"""Executable canonical MT body contract; legacy syntax is deliberately separate."""
from pathlib import Path

from kg2_methods import parse_mt
from mt_descriptor import parse_descriptor
from mt_source_document import sections


def validate_structure(source, *, catalog=None):
    from mt_class_features import ClassResolver, class_header, uses_class_features
    if uses_class_features(source):
        if catalog is None:
            raise ValueError('MT inheritance and replacement require a library catalogue')
        root = Path(catalog['source_root'])
        header = class_header(source)
        if header is None:
            raise ValueError('Expected one MT class declaration')
        name = header['name']
        files = [root / record['source_path'] for record in catalog['templates']]
        candidates = [path for path in files if path.stem == name]
        path = candidates[0] if len(candidates) == 1 else root / (name + '.mt')
        resolver = ClassResolver(root, files, {path.relative_to(root).as_posix(): source})
        record = parse_mt(path, root, source=source, resolver=resolver)
        return validate_structure(record['effective_source'], catalog=catalog)
    blocks={row['name']:row for row in sections(source)}
    allowed={'descriptor','naturalLanguage','methodSignature','configuration','components',
             'expressions','algorithm','primitive','annotation','declarations','constraints',
             'contract','engineering','implementation'}
    unknown=set(blocks)-allowed
    if unknown:raise ValueError('Outside the canonical executable contract: '+', '.join(sorted(unknown)))
    definition=parse_descriptor(source)
    # The actual catalogue parser checks intrinsic signatures and argument routes.
    record=parse_mt(Path('contract')/(definition['name']+'.mt'),Path('contract'),source=source)
    if 'contract' in blocks or definition['metadata'].get('role')=='Declaration':
        role='interface' if 'contract' in blocks else 'declaration'
        if record['methods'] or record.get('method_signature'):
            raise ValueError('Library contracts/declarations cannot claim an executable signature')
        if role=='interface' and (definition['metadata'].get('role')!='Interface' or not definition['interfaces']):
            raise ValueError('An interface requires explicit role Interface and declared fields')
        return {'name':definition['name'],'role':role,'sections':list(blocks),'inputs':[],'outputs':[],'operation':None}
    signature=record.get('method_signature')
    if not signature:raise ValueError('An executable MT requires an explicit methodSignature')
    configured={row['id']:row for row in definition['parameters']}
    for port in signature['value_inputs']:
        parameter=configured.get((port.get('source') or '').removeprefix('configuration.'))
        if not (port.get('source') or '').startswith('configuration.') or not parameter or parameter['type']!=port['type']:
            raise ValueError('Each public value input must have a matching configuration parameter: '+port['name'])
    if 'primitive' in blocks or definition.get('algorithm_operation'):
        role='primitive'
        if any(port.get('source') for port in signature['outputs']):
            raise ValueError('Primitive output names are the intrinsic result contract, not scripted source mappings')
    elif 'algorithm' in blocks:
        from mt_collection_components import body_statements
        rows=list(body_statements(definition['body']))
        role='algorithm' if any(r['kind'] in {'forEach','if','append','map'} for r in rows) else 'composition' if any(r['kind']=='module' for r in rows) else 'expression'
    elif 'components' in blocks:role='composition'
    elif 'expressions' in blocks:role='expression'
    else:raise ValueError('Choose an explicit canonical body mode')
    if not record['methods']:raise ValueError('A canonical executable body must define a result producer')
    if catalog is not None and record['methods'][0].get('mt_body') is not None and not record['methods'][0].get('composite'):
        from mt_iteration import validate_iterations
        validate_iterations(record['methods'][0],catalog)
    return {'name':definition['name'],'role':role,'sections':list(blocks),
            'execution':definition['metadata'].get('execution'),
            'inputs':signature['value_inputs'],'outputs':signature['outputs'],
            'operation':record['methods'][0]['operation']}
