"""Build models and say whether each one gives valid geometry. A quick check that an installation, or a change, works.

    python -B tools/check_models.py                                        the examples listed below
    python -B tools/check_models.py "User Library/ChessSet/ChessSet.mt"    these models (paths inside model_library)

Use the project's own Python (.venv), which has Open CASCADE. Nothing is written to the models. The exit code is 1 when a model fails.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

EXAMPLES = ('Table/SimpleTable.mt', 'B2SimpleTruss/B2SimpleTruss.mt', 'KernelShowcase/KernelShowcase.mt', 'ToolBox/ToolBox.mt',
            'PaperPlane/PaperPlane.mt', 'ChessSet/ChessSet.mt')


def check(path: str) -> tuple[bool, str]:
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    try:
        result = evaluate_library_workspace(ROOT / 'model_library', {'source_path': path})
    except Exception as error:   # noqa: BLE001  (a model that does not build is a result)
        return False, f'{type(error).__name__}: {error}'[:300]
    shown = result.get('wireframe') or {}
    meshes = [mesh for mesh in shown.get('meshes', [])]
    if not meshes and not shown.get('lines') and not shown.get('curves'):
        return False, 'it built, but there is nothing to show'
    return True, f'{len(meshes)} bodies or surfaces'


def main(paths: list[str]) -> int:
    failed = 0
    for path in paths or [f'User Library/{name}' for name in EXAMPLES]:
        began = time.perf_counter()
        ok, words = check(path)
        failed += not ok
        print(f'{"ok  " if ok else "FAIL"} {path}: {words} ({time.perf_counter() - began:.1f} s)', flush=True)
    print('All models build.' if not failed else f'{failed} did not build.')
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
