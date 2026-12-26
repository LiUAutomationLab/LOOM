"""Complete the source-structure migration of the five registered projects.

This changes MT syntax and explicit root interfaces, never modelling laws.
The manifest defines the scope, including each project's library and examples.
"""

from mtstudio.documents.role import is_document_source
from mtstudio.paths import REPO_ROOT
import argparse
import json
from pathlib import Path

from mtstudio.language.kg2_methods import compile_catalog
from mtstudio.tooling.migrate_standard_library import code_replace, convert
from mtstudio.language.mt_source_document import sections
from mtstudio.tooling.unify_mt_algorithms import unified_source
from mtstudio.language.path_scope import mt_files

ROOT = REPO_ROOT
ROOT_PORTS = {
    'B1': [('Integer', 'stationCount'), ('Length', 'length'), ('Length', 'radius'), ('Ratio', 'variation')],
    'B2': [('Integer', 'runCount'), ('Length', 'length'), ('Length', 'height'), ('Length', 'jointRadius')],
}
ROOT_OUTPUTS = {
    'B1': [('Surface', 'skin', 'pipe.skin'), ('List<Station>', 'stations', 'pipe.stations'),
           ('List<Profile>', 'sections', 'pipe.sections'), ('Integer', 'count', 'pipe.count')],
    'B2': [('List<Curve>', 'beams', 'truss.beams'), ('List<Solid>', 'joints', 'truss.joints'),
           ('List<Point>', 'jointCenters', 'truss.jointCenters'), ('Line', 'baseline', 'baseline.line')],
}


def active_files(root):
    manifest = json.loads((ROOT / 'tests/benchmarks/manifest.json').read_text(encoding='utf8'))
    result = {}
    for case in manifest['benchmarks']:
        project = root / Path(case['source_path']).parent
        for path in sorted(mt_files(project)):
            if not path.resolve().is_relative_to(project.resolve()):
                raise ValueError('Project source escapes its folder')
            if is_document_source(path.read_text(encoding='utf8', errors='replace')[:8000]):   # a drawing or a spec filed beside the model is a document: not a class, and not parsed as one
                continue
            result[path.relative_to(root).as_posix()] = case
    return result


def migration_sources(root):
    root = Path(root)
    catalog = compile_catalog(root)
    changes = {}
    for relative, case in active_files(root).items():
        source = (root / relative).read_text(encoding='utf8')
        before = source
        names = {s['name'] for s in sections(source)}
        if relative == case['source_path'] and 'methodSignature' not in names:
            if case['id'] not in ROOT_PORTS:
                raise ValueError('Root needs a reviewed public interface: ' + relative)
            ports = [f'value {t} {n} source configuration.{n};' for t, n in ROOT_PORTS[case['id']]]
            ports += [f'output {t} {n} source geometry.{ref};' for t, n, ref in ROOT_OUTPUTS[case['id']]]
            at = next(s['start'] for s in sections(source) if s['name'] == 'configuration')
            source = source[:at] + 'methodSignature {\n    ' + '\n    '.join(ports) + '\n  }\n  ' + source[at:]
        if names & {'geometry', 'collections', 'geometryObjects', 'geometryMethods'}:
            source = unified_source(convert(source, {'path': relative, 'role': 'composition'}, catalog))
        if relative == 'User Library/GrasshopperBenchmarks/Parts/Made/VariablePipe.mt':
            # The old Count used an Item/Type compatibility specialization;
            # direct calls use the standard, explicitly typed count method.
            source = code_replace(source, r'\bmodule\s+Collections\.Count\s+size\s*;',
                                  lambda m: 'module Collections.Lists.CountItems<Station> size;')
            source = code_replace(source, r'[ \t]*\bsize\.itemType\s*=\s*Station\s*;', lambda m: '')
        if source != before:
            changes[relative] = source
    prospective = compile_catalog(root, source_overrides=changes)
    if prospective['problems']:
        raise ValueError(str(prospective['problems']))
    from mtstudio.language.mt_structure_contract import validate_structure
    for relative in active_files(root):
        source = changes.get(relative, (root / relative).read_text(encoding='utf8'))
        validate_structure(source, catalog=prospective)
    return changes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    library = ROOT / 'model_library'
    changed = migration_sources(library)
    if args.apply:
        for relative, source in changed.items():
            with (library / relative).open('w', encoding='utf8', newline='') as out:
                out.write(source)
    print(json.dumps({'applied': args.apply, 'changed': len(changed), 'files': list(changed)}, indent=2))
