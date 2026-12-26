"""Move instance declarations into algorithm without changing modelling laws."""
import json
import re
from pathlib import Path

from mtstudio.language.mt_source_document import sections, mask, closing, read_source
from mtstudio.tooling.migrate_standard_library import code_replace, format_sections
from mtstudio.language.path_scope import mt_files


def direct_module_source(source):
    blocks={s['name']:s for s in sections(source)}
    if 'algorithm' not in blocks or {'geometry','geometryObjects','geometryMethods','collections'} & blocks.keys():
        return source
    original=source
    declaration=blocks.get('components')
    if declaration:
        body=declaration['body']
        source=source[:declaration['start']]+source[declaration['end']:]
        algorithm=next(s for s in sections(source) if s['name']=='algorithm')
        source=source[:algorithm['open']+1]+body+source[algorithm['open']+1:]
    # Flatten legacy local declaration groups in place; preserve all statements,
    # comments and loop/branch boundaries. Strings/comments are masked.
    while True:
        clean=mask(source);match=re.search(r'\bcomponents\s*\{',clean)
        if not match:break
        start=clean.index('{',match.start());end=closing(clean,start)
        source=source[:match.start()]+source[start+1:end]+source[end+1:]
    source=code_replace(source,r'\bcomponents\.',lambda m:'algorithm.')
    from mtstudio.language.mt_diagram_annotations import _diagram, PLACE
    _,diagram=_diagram(source)
    if diagram:
        def pin(match):
            key=json.loads(match[1]) if match[1].startswith('"') else match[1]
            if not key.startswith('body:components.'):return match[0]
            return 'place '+json.dumps('body:algorithm.'+key[len('body:components.'):])+' x '+match[2]+' y '+match[3]+';'
        source=source.replace(diagram,PLACE.sub(pin,diagram),1)
    return format_sections(source) if source!=original else source


def migration_sources(root):
    root=Path(root);result={}
    for path in sorted(mt_files(root)):
        # Explicitly paused project: do not modify it as a side effect.
        if 'ThreeSectionWingLoft' in path.parts:continue
        source=read_source(path);changed=direct_module_source(source)
        if source!=changed:result[path.relative_to(root).as_posix()]=changed
    return result
