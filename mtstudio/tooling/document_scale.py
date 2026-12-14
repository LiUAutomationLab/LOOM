"""Scale test of the document index (docs/architecture/MT_DOCUMENTS.md §16.3 step 0).

Writes a synthetic library of N invented documents (standards with typed tables and limits, specifications that cite them, mail threads) into a
temporary folder and times the paths every request takes: the cache stamp, a cold index build, a warm call, a rebuild after one edit, search,
the register listing, one read, comparison and a table lookup.

    python -m mtstudio.tooling.document_scale 300 1000
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

from mtstudio.documents import compare, library, links, lookup, search

SIZES = ['M3', 'M4', 'M5', 'M6', 'M8', 'M10', 'M12']


def standard(n: int) -> str:
    rows = '\n'.join(f'        row "{size}", "steel", {3 + i}, "{1 + n % 5 + i}.0 - {2 + n % 5 + i}.5";' for i, size in enumerate(SIZES))
    return f'''MT Std{n} {{
  descriptor {{ role Document; id "STD-{n}"; title "Standard {n} fastening"; revision A; status released; profile norm; genre specification; origin external; }}
  document {{
    section "1 Scope" {{
      requirement R-{n}-1 shall "Span limit {n}" : Plate.span <= {0.1 + (n % 7) * 0.05:.2f} m;
      note "Applies to fasteners of group {n % 20}. See STD-{(n + 1) % 1000}.";
      table T-1 "Torque by size {n}" {{
        columns "Size", "Material", "Diameter [mm]", "Torque [Nm]";
{rows}
      }}
    }}
  }}
}}
'''


def specification(n: int, standards: int) -> str:
    return f'''MT Spec{n} {{
  descriptor {{ role Document; id "SPEC-{n}"; title "Specification {n}"; revision A; status draft; profile norm; genre specification; origin internal; }}
  about {{ object Plate; level type; }}
  document {{
    section "1 Size" {{
      requirement R-1 shall "Span {n}" : Plate.span <= {0.2 + (n % 5) * 0.02:.2f} m derivedFrom "STD-{n % max(standards, 1)}#R-{n % max(standards, 1)}-1";
      value V-1 cited "Torque" 3.4 Nm from "STD-{n % max(standards, 1)}@A#T-1[M5, steel, Torque]";
    }}
  }}
}}
'''


def mail(n: int) -> str:
    return f'''MT Mail{n} {{
  descriptor {{ role Document; id "MAIL-{n}"; title "Thread {n}"; revision A; status draft; profile correspondence; genre mail; origin customer; }}
  document {{
    message M-1 from "buyer@example.com" to "eng@example.com" date "2026-11-04T10:00:00+01:00" messageId "<m{n}@example.com>" subject "Plate mass {n}" {{
      paragraph "The plate must weigh less than {5 + n % 4} g. See STD-{n % 50}." at line 1 confidence 0.95 review extracted;
      requirement E-1 shall "The plate must weigh less than {5 + n % 4} g." {{ statement "The plate must weigh less than {5 + n % 4} g."; limit < {5 + n % 4} g; at line 1; confidence 0.5; review extracted; }}
    }}
  }}
}}
'''


def make_library(root: Path, total: int) -> dict:
    """About 40% standards, 30% specifications, 30% mail, in one project and in the shared Standards."""
    standards, specs = int(total * 0.4), int(total * 0.3)
    (root / 'User Library' / 'Scale' / 'Documents').mkdir(parents=True)
    (root / 'User Library' / 'Scale' / 'Plate.mt').write_text(
        'MT Plate {\n  descriptor { usage Template; }\n  methodSignature { value Length span source configuration.span; }\n'
        '  configuration { parameter Length span domain [0.05 m, 0.5 m] default 0.12 m; }\n  algorithm { }\n}\n', encoding='utf-8')
    for n in range(standards):
        folder = root / 'Standards' / f'STD-{n}'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f'Std{n}.mt').write_text(standard(n), encoding='utf-8')
    for n in range(specs):
        (root / 'User Library' / 'Scale' / 'Documents' / f'Spec{n}.mt').write_text(specification(n, standards), encoding='utf-8')
    for n in range(total - standards - specs):
        (root / 'User Library' / 'Scale' / 'Documents' / f'Mail{n}.mt').write_text(mail(n), encoding='utf-8')
    return {'standards': standards, 'specifications': specs, 'mail': total - standards - specs}


def timed(label: str, function, repeat: int = 1) -> tuple[float, object]:
    start, result = time.perf_counter(), None
    for _ in range(repeat):
        result = function()
    return (time.perf_counter() - start) / repeat * 1000, result


def measure(total: int) -> dict:
    root = Path(tempfile.mkdtemp())
    try:
        counts = make_library(root, total)
        library._PARSED.clear()
        links._CACHE.clear()
        out = {'documents': total, **counts}
        out['stamp_ms'], _ = timed('stamp', lambda: links._stamp(root, 'Scale'))
        tracemalloc.start()
        out['cold_build_ms'], index = timed('cold', lambda: links.index_for(root, 'Scale'))
        out['memory_mb'] = round(tracemalloc.get_traced_memory()[0] / 1e6, 1)
        tracemalloc.stop()
        out['indexed'], out['links'], out['errors'] = len(index.docs), len(index.links), len(index.errors)
        out['warm_ms'], _ = timed('warm', lambda: links.index_for(root, 'Scale'), 5)
        target = root / 'User Library' / 'Scale' / 'Documents' / 'Spec0.mt'
        target.write_text(target.read_text(encoding='utf-8') + '\n', encoding='utf-8')
        out['rebuild_after_edit_ms'], _ = timed('rebuild', lambda: links.index_for(root, 'Scale'))
        out['search_first_ms'], _ = timed('search', lambda: search.search(root, 'span limit plate'))
        out['search_ms'], _ = timed('search', lambda: search.search(root, 'torque by size fastening'), 5)
        out['listing_ms'], _ = timed('listing', lambda: library.listing(root, 'Scale'))
        out['read_ms'], _ = timed('read', lambda: library.read(root, 'User Library/Scale/Documents/Spec1.mt'), 5)
        out['lookup_ms'], found = timed('lookup', lambda: lookup.lookup(links.index_for(root, 'Scale'), 'STD-3#T-1', {'Size': 'M5'}, 'Torque'), 5)
        out['lookup_status'] = found['status']
        out['conflicts_ms'], result = timed('conflicts', lambda: compare.conflicts(links.index_for(root, 'Scale')))
        out['statements'], out['conflict_rows'] = result['statements'], len(result['conflicts'])
        return {key: (round(value, 1) if isinstance(value, float) else value) for key, value in out.items()}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main(argv: list[str]) -> int:
    for size in [int(arg) for arg in argv] or [100, 300, 1000]:
        print(measure(size), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
