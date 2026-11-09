"""Check that the annotated reference still matches the LOOM source.

Run from the LOOM folder:  python tutorials/loom-wing-agent/reference/check_reference.py
Each excerpt in excerpts.json is located again (by function or marker) and its text hash compared.
"""
import ast, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[2]


def locate(item):
    text = (ROOT / item['file']).read_text(encoding='utf-8')
    lines = text.split('\n')
    if item['qual']:
        node = ast.parse(text)
        for part in item['qual'].split('.'):
            node = next(n for n in ast.walk(node) if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Assign)) and
                        (getattr(n, 'name', None) == part or (isinstance(n, ast.Assign) and any(getattr(t, 'id', None) == part for t in n.targets))))
        a = min([d.lineno for d in getattr(node, 'decorator_list', [])] + [node.lineno]); b = node.end_lineno
    else:
        a = next(i for i, l in enumerate(lines, 1) if item['start'] in l)
        b = next(i for i, l in enumerate(lines, 1) if i >= a and item['end'] in l)
    return a, b, hashlib.sha256('\n'.join(lines[a - 1:b]).encode()).hexdigest()


changed = 0
for item in json.loads((HERE / 'excerpts.json').read_text()):
    name = item['qual'] or item['start'].strip()[:40]
    try:
        a, b, h = locate(item)
    except (StopIteration, FileNotFoundError):
        print(f'MISSING  {item["file"]}: {name}'); changed += 1; continue
    if h != item['sha256']:
        print(f'CHANGED  {item["file"]}: {name} (now lines {a}-{b})'); changed += 1
    elif (a, b) != (item['first_line'], item['last_line']):
        print(f'MOVED    {item["file"]}: {name} lines {item["first_line"]}-{item["last_line"]} -> {a}-{b}'); changed += 1
    else:
        print(f'ok       {item["file"]}: {name}')
print('Reference is up to date.' if not changed else f'{changed} excerpt(s) need review: rebuild the reference page.')
sys.exit(1 if changed else 0)
