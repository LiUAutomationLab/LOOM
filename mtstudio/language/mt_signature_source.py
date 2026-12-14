"""Exact authored signature locations for graph boundaries, never extra MT instances."""
from mtstudio.language.mt_descriptor import Parser
from mtstudio.language.mt_source_document import sections,statements


def signature_locations(source):
    section=next((s for s in sections(source) if s['name']=='methodSignature'),None)
    if not section:return None
    result={'section':{'start':section['start'],'end':section['end'],
                       'line':source.count('\n',0,section['start'])+1},'inputs':{},'outputs':{}}
    offset=section['open']+1
    for statement in statements(section['body']):
        parser=Parser(statement)
        if parser.tokens:
            role=parser.name()
            if role=='static':role=parser.name()
            if role in {'input','value','output'}:
                parser.type_name();name=parser.name()
                first,last=parser.tokens[0],parser.tokens[-1]
                start,end=offset+first[2],offset+last[2]+len(last[1])
                result['outputs' if role=='output' else 'inputs'][name]={
                    'start':start,'end':end,'line':source.count('\n',0,start)+1,
                    'declaration':source[start:end],'symbol':name}
        offset+=len(statement)
    return result
