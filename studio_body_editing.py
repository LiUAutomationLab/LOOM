"""Small source-span edits for authored MT expressions, never a canvas model."""
import re

from mt_descriptor import Parser, parse_descriptor
from mt_source_document import sections, statements, mask


def declarations(source):
    """Expression spans in the original text, including comments/trivia elsewhere."""
    parsed=parse_descriptor(source)['body']
    if parse_descriptor(source)['metadata'].get('execution')=='Dataflow' or any(s['name']=='algorithm' for s in sections(source)) or any(r['kind'] in {'forEach','if'} for r in parsed):
        from mt_control_graph import statement_paths
        rows=[]
        for key,scope,row in statement_paths(parsed):
            field='sequence' if row['kind']=='forEach' else 'condition' if row['kind']=='if' else 'expression'
            if field+'_span' not in row:continue
            start,end=row[field+'_span']
            rows.append({'id':key,'symbol':row.get('id',row['kind']),'scope':scope,'kind':row['kind'],
                         'type':row.get('type'),'field':field,'expression':source[start:end],
                         'start':start,'end':end,'readonly':False,'line':row['line'],
                         'source_text':source[slice(*row['span'])]})
        return rows
    rows = []
    loops=[r for r in parse_descriptor(source)['body'] if r['kind']=='forEach']
    loop_index=0
    for section in sections(source):
        if section['name'] not in {'geometry', 'collections'}: continue
        offset = section['open'] + 1
        body_index = 0
        for statement in statements(section['body']):
            clean = mask(statement)
            let = re.match(r'\s*let\s+(\w+(?:<\w+>)?)\s+(\w+)\s*=', clean)
            check = re.match(r'\s*check\s+', clean)
            if let or check:
                header = let or check
                start = header.end()
                end = clean.rfind(';')
                while start < end and statement[start].isspace(): start += 1
                while end > start and statement[end - 1].isspace(): end -= 1
                symbol = let[2] if let else 'check' + str(body_index)
                rows.append({'id': 'body:' + ('collections.' if section['name'] == 'collections' else '') + symbol, 'symbol': symbol,
                    'scope': section['name'],
                    'type': let[1] if let else 'Boolean', 'kind': 'let' if let else 'check',
                    'expression': statement[start:end], 'start': offset + start, 'end': offset + end})
            elif re.match(r'\s*for\s+each\b',clean):
                loop=loops[loop_index];loop_index+=1
                rows.append({'id':'body:'+('collections.' if section['name']=='collections' else '')+loop['id'],
                    'symbol':loop['id'],'scope':section['name'],'kind':'forEach','readonly':True,
                    'source_text':statement.strip(),'start':offset,'end':offset+len(statement),
                    'line':source.count('\n',0,offset)+1})
            if re.match(r'\s*(?:let|check|module|map)\b', clean): body_index += 1
            offset += len(statement)
    return rows


def parse_expression(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 32000:
        raise ValueError('Enter one bounded MT expression')
    parser = Parser(text)
    node = parser.expression()
    if parser.peek(): raise ValueError('Expected one MT expression, without a declaration or trailing statement')
    return node


def edit_expression(root, payload):
    from studio_source_editing import authored_workspace
    source, relative = payload['source'], payload['source_path']
    if payload.get('field')=='section':
        section=next((s for s in sections(source) if s['name']==payload.get('scope')),None)
        if not section or section['name'] not in {'expressions','geometry','collections','components','algorithm','declarations'}:raise ValueError('Choose an executable MT section')
        from mt_source_document import closing
        wrapped='{'+payload['expression']+'}'
        if closing(mask(wrapped),0)!=len(wrapped)-1:raise ValueError('Edit one section body, without section boundaries')
        row={'start':section['open']+1,'end':section['end']-1}
    elif payload.get('field')=='insert':
        from mt_control_graph import statement_paths
        if payload.get('owner'):
            statement=next((r for key,_,r in statement_paths(parse_descriptor(source)['body']) if key==payload['owner']),None)
            span=statement and statement.get(payload.get('branch','body')+'_span')
            if not span:raise ValueError('No existing MT body at this insertion point; add the branch in MT source')
            end=span[1]
        else:
            section=next((s for s in sections(source) if s['name']==payload.get('scope')),None)
            if not section or section['name'] not in {'geometry','collections','components','expressions','algorithm'}:raise ValueError('Choose an existing executable section')
            end=section['end']-1
        row={'start':end,'end':end}
    elif payload.get('field')=='statement':
        from mt_control_graph import statement_paths
        statement=next((r for key,_,r in statement_paths(parse_descriptor(source)['body']) if key==payload['node_id']),None)
        span=statement and statement.get('span')
        row={'start':span[0],'end':span[1]} if span else None
    elif payload.get('field')=='binding':
        from mt_control_graph import statement_paths
        statement=next((r for key,_,r in statement_paths(parse_descriptor(source)['body']) if key==payload['node_id']),None)
        span=statement and statement.get('binding_spans',{}).get(payload.get('port'))
        row={'start':span[0],'end':span[1]} if span else None
    else:row = next((r for r in declarations(source) if r['id'] == payload['node_id']), None)
    if row is None: raise ValueError('Expression node is missing from the current MT source')
    text = payload['expression']
    if payload.get('field') not in {'statement','insert','section'}:parse_expression(text)
    if payload.get('field')=='insert':
        # Exactly one executable statement; never allow a section/class boundary escape.
        parser=Parser(text)
        if payload.get('scope')=='algorithm':parser.in_algorithm=True
        if payload.get('scope')=='components':
            parser.take('module');parser.class_name();parser.name();parser.take(';')
        elif payload.get('scope')=='expressions' and parser.peek() not in {'let','check'}:
            parser.expression();parser.take('=');parser.expression();parser.take(';')
        else:
            statement=parser.body_statement()
            # One source-backed declaration group may include its direct input
            # bindings. Other insertions remain a single statement/control block.
            if statement['kind'] in {'componentGroup','module'} and parse_descriptor(source).get('unified_algorithm'):
                while parser.peek():
                    if parser.body_statement()['kind']!='binding':
                        raise ValueError('An MT module insertion may only include its input bindings')
        if parser.peek():raise ValueError('Insert exactly one MT statement or control block')
        text='\n    '+text.strip()+'\n  '
    changed = source[:row['start']] + text + source[row['end']:]
    parse_descriptor(changed)
    result = authored_workspace(root, relative, changed)
    validate_body_workspace(result)
    if result.get('compilation_error'): raise ValueError(result['compilation_error'])
    if result.get('evaluation_error') and 'unresolved value input' not in result['evaluation_error']:
        raise ValueError(result['evaluation_error'])
    return result


def module_bindings(source, scope, symbol):
    """Locate an actual module's argument expressions without reserializing MT."""
    for section in sections(source):
        if section['name'] != scope: continue
        offset = section['open'] + 1
        for statement in statements(section['body']):
            clean = mask(statement)
            match = re.match(r'\s*(module|map)\s+[\w.]+(?:\s*<[^;{}]+>)?\s+' + re.escape(symbol) + r'\b', clean)
            if match:
                header = re.match(r'\s*map\s+[\w.]+\s+\w+\s+over\s+(.+?)\s+as\s+\w+\s*(\{)', clean, re.S) if match[1] == 'map' else None
                opened, end = header.start(2) if header else clean.find('{'), clean.rfind('}')
                cursor, spans = offset + opened + 1, {}
                for argument in statements(statement[opened + 1:end]):
                    masked = mask(argument)
                    binding = re.match(r'\s*(\w+)\s*=\s*', masked)
                    if binding:
                        start, finish = binding.end(), masked.rfind(';')
                        while finish > start and argument[finish - 1].isspace(): finish -= 1
                        spans[binding[1]] = (cursor + start, cursor + finish)
                    cursor += len(argument)
                return spans
            offset += len(statement)
    raise ValueError('No matching MT module instance in the current section')


def iteration_sequence_span(source, scope, symbol):
    for section in sections(source):
        if section['name'] != scope: continue
        offset = section['open'] + 1
        for statement in statements(section['body']):
            match = re.match(r'\s*map\s+[\w.]+\s+' + re.escape(symbol) + r'\s+over\s+(.+?)\s+as\s+\w+\s*\{', mask(statement), re.S)
            if match: return offset + match.start(1), offset + match.end(1)
            offset += len(statement)
    raise ValueError('No matching ordered MT instantiation')


def validate_body_workspace(result, *, allow_incomplete=False):
    if result.get('body_graph', {}).get('basis') in {'MT module instances','MT source control flow'}:
        from mt_iteration import validate_iterations
        definition = next(m for m in result['catalog']['methods'] if m['source_path'] == result['entry']['source_path'])
        if not definition.get('composite'):validate_iterations(definition, result['catalog'],allow_incomplete=allow_incomplete)


def edit_graph(root, payload):
    """Edit actual MT declarations and bindings while a graph is being wired."""
    from studio_source_editing import authored_workspace
    from mt_control_graph import statement_paths
    from mt_signature_source import signature_locations
    source, relative = payload['source'], payload['source_path']
    parsed = parse_descriptor(source)
    if not parsed.get('unified_algorithm'):
        raise ValueError('Graph editing requires an MT algorithm body')
    rows = {key: row for key, _, row in statement_paths(parsed['body'])}
    replacements = []
    if payload['action'] == 'insert':
        from kg2_methods import compile_catalog
        from mt_descriptor import qualified_name
        from studio_library import source_path
        path = source_path(root, payload['method_path'])
        if path == source_path(root, relative):raise ValueError('An MT cannot instantiate itself')
        catalog = compile_catalog(root,source_overrides={relative:source})
        method = next((m for m in catalog['methods'] if m['source_path']==payload['method_path'] and m.get('method_signature')),None)
        if not method:raise ValueError('Choose an MT with an explicit method signature')
        name = 'new' + method['mt_name']
        used = set(re.findall(r'\b[A-Za-z_]\w*\b',mask(source)))
        symbol = name
        index = 2
        while symbol in used:
            symbol = name + str(index)
            index += 1
        owner = rows.get(payload.get('owner'))
        if payload.get('owner'):
            span = owner and owner.get(payload.get('branch','body')+'_span')
            if not span:raise ValueError('Choose an existing loop or branch body')
            end = span[1]
        else:
            end = next(s for s in sections(source) if s['name']=='algorithm')['end']-1
        replacements.append((end,end,'\n    module '+qualified_name(root,path)+' '+symbol+';\n  '))
    elif payload['action'] == 'delete':
        removed = set(payload.get('node_ids',[]))
        for key in removed:
            row = rows.get(key)
            if not row or not row.get('span'):raise ValueError('Select an MT module or statement to delete')
            replacements.append((*row['span'],''))
            replacements.extend((*span,'') for span in row.get('binding_statement_spans',{}).values())
            replacements.extend((*setting['span'],'') for setting in row.get('visibility',[]))
        outputs = signature_locations(source)['outputs']
        for connection in payload.get('connections',[]):
            target, port = connection['target'], connection['target_port']
            if target in removed:continue
            if target=='body:@outputs':
                declaration=outputs.get(port)
                if not declaration:raise ValueError('Unknown class output')
                text=re.sub(r'\bsource\s+[\w.]+','source algorithm.unconnected_'+port,declaration['declaration'])
                replacements.append((declaration['start'],declaration['end'],text))
            else:
                row=rows.get(target)
                span=row and row.get('binding_statement_spans',{}).get(port)
                if not span:raise ValueError('This connection comes from scripted control flow. Edit its MT source or open the loop to select a module input.')
                replacements.append((*span,''))
    elif payload['action']=='connect_output':
        declaration=signature_locations(source)['outputs'].get(payload['port'])
        if not declaration:raise ValueError('Unknown class output')
        expression=payload['expression']
        if not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+',expression):raise ValueError('Connect an explicit MT output reference')
        text=re.sub(r'\bsource\s+[\w.]+','source '+expression,declaration['declaration'])
        replacements.append((declaration['start'],declaration['end'],text))
    else:
        raise ValueError('Unknown graph edit')
    # Deleting a control region includes the spans of its selected children.
    unique=sorted(set(replacements),key=lambda item:(item[0],-item[1]))
    patches=[]
    for patch in unique:
        if patches and patch[0]<patches[-1][1]:continue
        patches.append(patch)
    changed=source
    for start,end,text in reversed(patches):changed=changed[:start]+text+changed[end:]
    result=authored_workspace(root,relative,changed)
    validate_body_workspace(result,allow_incomplete=True)
    if result.get('compilation_error'):raise ValueError(result['compilation_error'])
    if payload['action']=='insert':
        result['inserted_node_id']=next(key for key,_,row in statement_paths(parse_descriptor(changed)['body']) if row.get('id')==symbol)
    return result


def edit_module(root, payload):
    from studio_source_editing import authored_workspace
    source, relative = payload['source'], payload['source_path']
    if payload.get('scope') in {'components','algorithm'}:
        parsed=parse_descriptor(source)
        from mt_control_graph import statement_paths
        row=next((r for key,scope,r in statement_paths(parsed['body']) if r['kind']=='module' and scope==payload['scope']
            and (key==payload['node_id'] if payload.get('node_id') else r['id']==payload['symbol'])),None)
        if not row:raise ValueError('No matching declared MT component')
        section=next((s for s in sections(source) if s['name']=='expressions'),None)
        insertion=row['binding_section_span'][1] if row.get('binding_section_span') else section['end']-1 if section else None
        if insertion is None:raise ValueError('Component wiring requires an algorithm or expressions body')
        replacements=[];additions=[]
        closing_indent=source[source.rfind('\n',0,insertion)+1:insertion]
        if closing_indent.strip():closing_indent='  '
        for port,text in payload['bindings'].items():
            parse_expression(text)
            span=row['binding_spans'].get(port)
            if span:replacements.append((*span,text))
            else:additions.append(f'{closing_indent}  {row["id"]}.{port} = {text};')
        for port,span in row.get('binding_statement_spans',{}).items():
            if port not in payload['bindings']:replacements.append((*span,''))
        if additions:
            newline='\r\n' if '\r\n' in source else '\n'
            replacements.append((insertion,insertion,newline+newline.join(additions)+newline+closing_indent))
        changed=source
        for start,end,text in sorted(replacements,reverse=True):changed=changed[:start]+text+changed[end:]
        result=authored_workspace(root,relative,changed)
        validate_body_workspace(result,allow_incomplete=True)
        if result.get('compilation_error'):raise ValueError(result['compilation_error'])
        if result.get('evaluation_error') and not result.get('incomplete_inputs') and 'unresolved value input' not in result['evaluation_error']:raise ValueError(result['evaluation_error'])
        return result
    if payload.get('node_id'):
        from mt_control_graph import statement_paths
        row=next((r for key,_,r in statement_paths(parse_descriptor(source)['body']) if key==payload['node_id'] and r['kind']=='module'),None)
        if not row:raise ValueError('No matching source module')
        spans=row['binding_spans']
    else:spans = module_bindings(source, payload['scope'], payload['symbol'])
    bindings = payload['bindings']
    if set(bindings) != set(spans): raise ValueError('Bindings must match the actual module declaration')
    replacements = []
    for port, text in bindings.items():
        parse_expression(text)
        replacements.append((*spans[port], text))
    if 'sequence' in payload:
        parse_expression(payload['sequence'])
        replacements.append((*iteration_sequence_span(source, payload['scope'], payload['symbol']), payload['sequence']))
    changed = source
    for start, end, text in sorted(replacements, reverse=True):
        changed = changed[:start] + text + changed[end:]
    result = authored_workspace(root, relative, changed)
    validate_body_workspace(result)
    if result.get('compilation_error'): raise ValueError(result['compilation_error'])
    if result.get('evaluation_error') and 'unresolved value input' not in result['evaluation_error']:
        raise ValueError(result['evaluation_error'])
    return result
