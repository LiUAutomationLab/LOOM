"""Convert executable Standard Library definitions to one algorithm body.

Only source form is changed. Public ports, modelling expressions, native
operations, class names, editor metadata, and diagram coordinates are retained.
"""
from mtstudio.paths import REPO_ROOT
import argparse
import json
from pathlib import Path
import re

from mtstudio.language.kg2_methods import compile_catalog
from mtstudio.tooling.migrate_standard_library import code_replace, format_sections
from mtstudio.language.mt_source_document import sections, mask, closing, read_source
from mtstudio.language.path_scope import mt_files

ROOT=REPO_ROOT


def unified_source(source):
    blocks={s['name']:s for s in sections(source)}
    if not {'expressions','primitive','algorithm'} & blocks.keys():return source
    # Legacy domain geometry/collections remain compatibility forms, not a
    # pretext to rewrite saved User Library projects in this migration.
    if {'geometry','geometryObjects','geometryMethods','collections'} & blocks.keys():return source
    for name in ('expressions','primitive'):
        if name in blocks:
            block=blocks[name]
            source=source[:block['start']]+'algorithm'+source[block['start']+len(name):]
            break
    # Local expressions wrappers are syntax only; keep their exact statements.
    while True:
        clean=mask(source);match=re.search(r'\bexpressions\s*\{',clean)
        if not match:break
        start=clean.index('{',match.start());end=closing(clean,start)
        source=source[:match.start()]+source[start+1:end]+source[end+1:]
    source=code_replace(source,r'\bexpressions\.',lambda m:'algorithm.')
    descriptor=next((s for s in sections(source) if s['name']=='descriptor'),None)
    if descriptor:
        text=code_replace(descriptor['body'],r'\bexecution\s+(?:Dataflow|Ordered|Unified)\s*;',lambda m:'')
        source=source[:descriptor['open']+1]+text+source[descriptor['end']-1:]
    from mtstudio.language.mt_diagram_annotations import _diagram, PLACE
    _,diagram=_diagram(source)
    if diagram:
        def move_pin(match):
            key=json.loads(match[1]) if match[1].startswith('"') else match[1]
            if not key.startswith('body:expressions.'):return match[0]
            key='body:algorithm.'+key[len('body:expressions.'):]
            return 'place '+json.dumps(key)+' x '+match[2]+' y '+match[3]+';'
        source=source.replace(diagram,PLACE.sub(move_pin,diagram),1)
    from mtstudio.language.direct_mt_modules import direct_module_source
    return direct_module_source(format_sections(source))


def migrate(root,apply=False):
    root=Path(root).resolve();changes={}
    for path in sorted(mt_files((root/'Standard Library'))):
        if not path.resolve().is_relative_to(root/'Standard Library'):raise ValueError('Standard Library path escapes its root')
        original=read_source(path);changed=unified_source(original)
        if changed!=original:changes[path.relative_to(root).as_posix()]=changed
    catalogue=compile_catalog(root,source_overrides=changes)
    if catalogue['problems']:raise ValueError(str(catalogue['problems']))
    from mtstudio.language.mt_iteration import validate_iterations
    for method in list(catalogue['methods']):
        if method.get('mt_body') is not None and not method.get('composite'):
            validate_iterations(method,catalogue)
    if apply:
        for relative,source in changes.items():
            with (root/relative).open('w',encoding='utf8',newline='') as out:out.write(source)
    return changes


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true')
    args=parser.parse_args();changed=migrate(ROOT/'model_library',args.apply)
    print(json.dumps({'changed':len(changed),'applied':args.apply,'files':list(changed)},indent=2))
