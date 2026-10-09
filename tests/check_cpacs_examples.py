"""Compile and evaluate downloaded CPACS XML examples through the MT importer."""

import sys
from pathlib import Path

from cpacs_wireframe import cpacs_wireframe_source
from kg2_methods import compile_catalog
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor


def main() -> int:
    catalog = compile_catalog(Path(__file__).resolve().parents[1] / 'model_library')
    failed = 0
    for file_name in sys.argv[1:]:
        path = Path(file_name)
        try:
            imported = cpacs_wireframe_source(path.read_text(encoding='utf-8-sig'),
                                               'ImportedCPACS', path.name)
            compiled = compile_descriptor(parse_descriptor(imported['source']), catalog)
            wireframe = compiled['wireframe']
            print(f'{path.name}: {imported["counts"]}; compiled '
                  f'{len(wireframe["points"])} points, {len(wireframe["edges"])} lines')
            for warning in imported['warnings']:
                print(f'  warning: {warning}')
        except (ValueError, OSError) as exc:
            failed += 1
            print(f'{path.name}: FAILED: {exc}')
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
