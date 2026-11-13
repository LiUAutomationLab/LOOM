"""Authored port bindings and source locations for MT method signatures."""
import re

from mt_descriptor import Parser
from mt_source_document import mask, sections, statements


def implements_statement(statement):
    return 'implements' in statement and re.match(r'\s*implements\b', mask(statement))


def interface_bindings(statement):
    """Parse one implements block without requiring a library or a valid body."""
    parser = Parser(statement)
    parser.take('implements')
    interface = parser.class_name()
    parser.take('{')
    bindings = {}
    while parser.peek() != '}':
        start = parser.tokens[parser.index][2] if parser.peek() else len(statement)
        name = parser.name()
        path = None
        if parser.peek() == 'source':
            parser.take('source')
            parts = [parser.name()]
            while parser.peek() == '.':
                parser.take('.')
                parts.append(parser.name())
            if len(parts) < 2:
                parser.fail('Use a qualified MT source reference', start)
            path = '.'.join(parts)
        end = parser.take(';')[2] + 1
        if name in bindings:
            parser.fail(f'Duplicate interface binding {name}', start)
        bindings[name] = {'source': path, 'start': start, 'end': end}
    parser.take('}')
    if parser.peek() == ';':
        parser.take(';')
    if parser.peek():
        parser.fail('Unexpected content after interface bindings')
    return interface, bindings


def canonical_input_source(source):
    """Rename only typed signature declaration keywords, preserving all values."""
    import re
    from mt_source_document import mask
    section=next((s for s in sections(source) if s['name']=='methodSignature'),None)
    if not section:return source
    edits=[];offset=section['open']+1
    for statement in statements(section['body']):
        match=re.match(r'\s*(value)\b',mask(statement))
        if match:edits.append((offset+match.start(1),offset+match.end(1)))
        offset+=len(statement)
    for start,end in reversed(edits):source=source[:start]+'input'+source[end:]
    return source


def signature_locations(source, signature=None):
    section=next((s for s in sections(source) if s['name']=='methodSignature'),None)
    if not section:return None
    result={'section':{'start':section['start'],'end':section['end'],
                       'line':source.count('\n',0,section['start'])+1},'inputs':{},'outputs':{}}
    offset=section['open']+1
    outputs = {row['name'] for row in (signature or {}).get('outputs', [])}
    for statement in statements(section['body']):
        if implements_statement(statement):
            _, bindings = interface_bindings(statement)
            for name, binding in bindings.items():
                start, end = offset + binding['start'], offset + binding['end']
                side = 'outputs' if name in outputs or (binding['source'] or '').startswith('algorithm.') else 'inputs'
                result[side][name] = {'start': start, 'end': end, 'line': source.count('\n', 0, start) + 1,
                                      'declaration': source[start:end], 'symbol': name}
            offset += len(statement)
            continue
        parser=Parser(statement)
        if parser.tokens:
            role=parser.name()
            if role=='redeclare':
                parser.take('output');role='output'
            if role=='static':role='input'
            if role in {'input','value','output'}:
                parser.type_name();name=parser.name()
                first,last=parser.tokens[0],parser.tokens[-1]
                start,end=offset+first[2],offset+last[2]+len(last[1])
                result['outputs' if role=='output' else 'inputs'][name]={
                    'start':start,'end':end,'line':source.count('\n',0,start)+1,
                    'declaration':source[start:end],'symbol':name}
        offset+=len(statement)
    return result
