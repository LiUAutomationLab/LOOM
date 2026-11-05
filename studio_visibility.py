"""Edit one public output's visibility in the same source draft/save workflow."""
from mt_descriptor import parse_descriptor
from mt_source_document import sections
from mt_visibility import geometric_type
from studio_source_editing import authored_workspace


def edit_visibility(root,payload):
    relative,source=payload['source_path'],payload['source']
    if type(payload.get('visible')) is not bool:raise ValueError('Visibility requires Boolean true or false')
    workspace=authored_workspace(root,relative,source)
    port=payload.get('port')
    spec=next((p for p in workspace['entry'].get('method_signature',{}).get('outputs',[]) if p['name']==port),None)
    if not spec or not geometric_type(spec['type']):raise ValueError('Select a declared geometric output')
    parsed=parse_descriptor(source)
    expression='true' if payload['visible'] else 'false'
    existing=next((r for r in parsed.get('output_visibility',[]) if r['port']==port),None)
    if existing:
        start,end=existing['expression_span'];source=source[:start]+expression+source[end:]
    else:
        algorithm=next((s for s in sections(source) if s['name']=='algorithm'),None)
        if not algorithm:raise ValueError('Migrate this MT to an algorithm body before editing visibility')
        # Section body excludes braces. Preserve all comments, bindings and layout.
        end=algorithm['end']-1
        source=source[:end]+f'  outputs.{port}.visibility = {expression};\n  '+source[end:]
    result=authored_workspace(root,relative,source)
    if result.get('compilation_error') or result.get('evaluation_error'):
        raise ValueError(result.get('compilation_error') or result.get('evaluation_error'))
    return result
