"""Drop the `arguments { ... }` blocks that only pass every input to the operation under its own name.

    python -m mtstudio.tooling.implicit_arguments [--write]

`operation x;` with no arguments block now routes every input by name (mt_descriptor), so such a block says nothing. A block is only
removed when the file's catalog record (kg2_methods.parse_mt) is the same without it, apart from the content hash; any block that renames,
computes or leaves out an argument stays.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from mtstudio.language.path_scope import mt_files

ROOT = Path(__file__).resolve().parents[2] / 'model_library'
BLOCK = re.compile(r'\r?\n[ \t]*arguments[ \t]*\{[^{}]*\}[ \t]*(?=\r?\n)')


def without_arguments(source: str) -> str | None:
    found = list(BLOCK.finditer(source))
    if len(found) != 1:
        return None
    return source[:found[0].start()] + source[found[0].end():]


def implicit_arguments(path: Path, root: Path, source: str) -> tuple[str, bool | None]:
    """(source without its arguments block, True) when the block says nothing; (source, False) when it says something; (source, None) when
    there is no single block to drop."""
    from mtstudio.language.kg2_methods import parse_mt
    if not re.search(r'\boperation\s+\w+\s*;', source) or 'arguments' not in source:
        return source, None
    shorter = without_arguments(source)
    if shorter is None:
        return source, None
    try:
        before, after = parse_mt(path, root, source=source), parse_mt(path, root, source=shorter)
    except ValueError:
        return source, False
    strip = lambda record: [{k: v for k, v in method.items() if k != 'content_hash'} for method in record['methods']]
    return (shorter, True) if strip(before) == strip(after) else (source, False)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    write, changed, kept = '--write' in argv, 0, 0
    for path in sorted(mt_files(ROOT)):
        source = path.read_bytes().decode('utf-8')   # line ends kept as they are
        shorter, dropped = implicit_arguments(path, ROOT, source)
        if dropped is None:
            continue
        if not dropped:
            kept += 1
            continue
        changed += 1
        if write:
            path.write_text(shorter, encoding='utf-8', newline='')
    print(('removed' if write else 'would remove'), changed, 'arguments blocks;', kept, 'kept (they say something)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
