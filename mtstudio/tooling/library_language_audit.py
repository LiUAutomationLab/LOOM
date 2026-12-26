"""Reproducible sanity check for every Collections and Geometry MT definition."""
from mtstudio.paths import REPO_ROOT
from pathlib import Path
import json
import re

from mtstudio.language.kg2_methods import compile_catalog
from mtstudio.language.mt_descriptor import parse_descriptor, qualified_name
from mtstudio.language.mt_source_document import require_local_frame, mask
from mtstudio.language.mt_method_ports import public_outputs
from mtstudio.language.path_scope import mt_files


def audit(root):
    root = Path(root).resolve()
    catalog = compile_catalog(root)
    classes = {qualified_name(root, root / row['source_path']): row for row in catalog['templates']}
    rows = []
    for path in sorted(mt_files((root / 'Standard Library'))):
        relative = path.relative_to(root).as_posix()
        if not relative.startswith(('Standard Library/Collections/', 'Standard Library/Geometry/', 'Standard Library/Math/')): continue
        errors = []
        source = path.read_text(encoding='utf-8-sig')
        try:
            descriptor = parse_descriptor(source)
            require_local_frame(source)
            record = next(item for item in catalog['templates'] if item['source_path'] == relative)
            methods = record['methods']
            if re.search(r'\bcompute\s*\{', mask(source)): errors.append('Obsolete compute wrapper')
            if re.search(r'\bcollect\s*\(|\d+\.\.\w', mask(source)): errors.append('Unparsed collection pseudo-syntax')
            if descriptor.get('outputs'): errors.append('Redundant geometry output declaration; use methodSignature')
            for module in [*descriptor['methods'], *descriptor['modules'], *[row for row in descriptor['body'] if row['kind'] in {'module', 'map'}]]:
                from mtstudio.language.mt_types import split_type
                if split_type(module['class'])[0] not in classes: errors.append('Unknown class ' + module['class'])
            for method in methods:
                signature = method.get('method_signature')
                if not signature: errors.append('Executable/discoverable method lacks explicit signature'); continue
                names = [port['name'] for port in public_outputs(signature)]
                if len(names) != len(set(names)): errors.append('Duplicate public outputs')
                declared = {port['name'] for port in [*signature['geometry_inputs'], *signature['value_inputs']]}
                def check(node):
                    if isinstance(node, list):
                        for item in node: check(item)
                    elif isinstance(node, dict):
                        if node.get('kind') == 'ref' and node['path'][0] == 'inputs' and node['path'][1] not in declared:
                            errors.append('Undeclared input ' + node['path'][1])
                        for item in node.values(): check(item)
                check(method.get('arguments', {})); check(method.get('mt_body', []))
                for port in signature['value_inputs']:
                    if port.get('source'):
                        parameter = next((p for p in descriptor['parameters'] if port['source'] == 'configuration.' + p['id']), None)
                        if not parameter or parameter['type'] != port['type']: errors.append('Invalid default source ' + port['name'])
            role = ('interface' if not methods else 'composition' if methods[0].get('composite') else
                    'expression/map body' if methods[0].get('mt_body') else 'primitive')
            support = methods[0]['runtime_support'] if methods else {'status': 'interface', 'detail': 'Data contract; no executable method'}
            row = {'path': relative, 'role': role, 'support': support,
                   'inputs': [p['name'] + ': ' + p['type'] for p in [*record.get('method_signature', {}).get('geometry_inputs', []), *record.get('method_signature', {}).get('value_inputs', [])]] if record.get('method_signature') else [],
                   'outputs': [p['name'] + ': ' + p['type'] for p in public_outputs(record['method_signature'])] if record.get('method_signature') else [],
                   'errors': errors}
        except (ValueError, StopIteration) as exc:
            row = {'path': relative, 'errors': [str(exc)], 'role': 'invalid', 'support': {'status': 'invalid'}}
        rows.append(row)
    return {'catalogue_problems': catalog['problems'], 'files': rows,
            'errors': sum(len(row['errors']) for row in rows) + len(catalog['problems'])}


if __name__ == '__main__':
    result = audit(REPO_ROOT / 'model_library')
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result['errors']))
