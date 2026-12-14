"""Executable canonical MT body contract; legacy syntax is deliberately separate."""
from pathlib import Path

from mtstudio.language.kg2_methods import parse_mt
from mtstudio.language.mt_descriptor import parse_descriptor
from mtstudio.language.mt_source_document import sections


def validate_structure(source, *, catalog=None):
    blocks={row['name']:row for row in sections(source)}
    allowed={'descriptor','naturalLanguage','methodSignature','configuration','components',
             'expressions','algorithm','primitive','annotation','declarations','constraints',
             'contract','engineering','implementation','knowledge'}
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
        from mtstudio.language.mt_collection_components import body_statements
        rows=list(body_statements(definition['body']))
        role='algorithm' if any(r['kind'] in {'forEach','if','append','map'} for r in rows) else 'composition' if any(r['kind']=='module' for r in rows) else 'expression'
    elif 'components' in blocks:role='composition'
    elif 'expressions' in blocks:role='expression'
    else:raise ValueError('Choose an explicit canonical body mode')
    if not record['methods']:raise ValueError('A canonical executable body must define a result producer')
    if catalog is not None and record['methods'][0].get('mt_body') is not None and not record['methods'][0].get('composite'):
        from mtstudio.language.mt_iteration import validate_iterations
        validate_iterations(record['methods'][0],catalog)
    return {'name':definition['name'],'role':role,'sections':list(blocks),
            'execution':definition['metadata'].get('execution'),
            'inputs':signature['value_inputs'],'outputs':signature['outputs'],
            'operation':record['methods'][0]['operation']}
