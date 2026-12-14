"""Keep the text of a STEP file: who exported it, and the part numbers, names and descriptions of its products.

    python tools/step_details.py "<assembly>.stp" "<project folder>" [--patch]

Writes reference/details.json: the file header (what program wrote it, when, to which schema), every PRODUCT (part number, name, description), the
assembly instances, the presentation layers, and how many styled colours there are. With --patch, the summary of each part class in stepparts/
and of the assembly says its part number, name and description, so the words are in the model, not only in a side file.
"""
import json
import re
import sys
from pathlib import Path


def read_details(path):
    data = Path(path).read_bytes()
    text = lambda b: b.decode('latin-1').replace("''", "'")

    def field(pattern, group=1):
        m = re.search(pattern, data[:20000], flags=re.S)
        return text(m.group(group)) if m else ''

    header = {
        'description': [text(x) for x in re.findall(rb"'((?:[^']|'')*)'", re.search(rb"FILE_DESCRIPTION\(\((.*?)\),", data[:20000], flags=re.S).group(1))] if re.search(rb"FILE_DESCRIPTION\(\((.*?)\),", data[:20000], flags=re.S) else [],
        'file_name': field(rb"FILE_NAME\('((?:[^']|'')*)'"),
        'time': field(rb"FILE_NAME\('(?:[^']|'')*','([^']*)'"),
        'originating_system': field(rb"FILE_NAME\([^;]*?,'((?:[^']|'')*)','((?:[^']|'')*)','((?:[^']|'')*)'\)", 1),
        'preprocessor': field(rb"FILE_NAME\([^;]*?,'((?:[^']|'')*)','((?:[^']|'')*)','((?:[^']|'')*)'\)", 2),
        'schema': field(rb"FILE_SCHEMA\(\('((?:[^']|'')*)'"),
    }
    products = [{'number': text(m.group(1)), 'name': text(m.group(2)), 'description': text(m.group(3))}
                for m in re.finditer(rb"#\d+\s*=\s*PRODUCT\('((?:[^']|'')*)','((?:[^']|'')*)','((?:[^']|'')*)'", data)]
    instances = [text(m.group(1)) for m in re.finditer(rb"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('((?:[^']|'')*)'", data)]
    layers = [text(m.group(1)) for m in re.finditer(rb"PRESENTATION_LAYER_ASSIGNMENT\('((?:[^']|'')*)'", data)]
    return {'source': Path(path).name, 'header': header, 'products': products, 'instances': instances, 'layers': layers,
            'styled_items': data.count(b'STYLED_ITEM'), 'colours': data.count(b'COLOUR_RGB'),
            'not_in_file': ['materials', 'mass properties', 'tolerances and dimensions', 'notes']}


def note_for(details, name):
    """A sentence for a part: its number and description when the file has one product of that name, else the numbers it could be."""
    rows = [p for p in details['products'] if p['name'] == name]
    if not rows:
        return ''
    if len(rows) == 1:
        p = rows[0]
        return f"Part {p['number']}, {p['name']}: {p['description']}."
    return f"{name} (one of the parts {', '.join(p['number'] for p in rows)}; {rows[0]['description']})."


def main(source, project_folder, patch=False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from mtstudio.studio.step_import import _text
    folder = Path(project_folder)
    details = read_details(source)
    (folder / 'reference').mkdir(exist_ok=True)
    (folder / 'reference' / 'details.json').write_text(json.dumps(details, indent=1, ensure_ascii=False), encoding='utf-8')
    if patch:
        parts = json.loads((folder / 'reference' / 'parts.json').read_text(encoding='utf-8'))['parts'] if (folder / 'reference' / 'parts.json').is_file() else {}
        for path in sorted((folder / 'stepparts').glob('*.mt')):
            text = path.read_text(encoding='utf-8')
            m = re.search(r'body\.path = "[^"]*/reference/([^"/]+)\.step"', text)
            if not m or m.group(1) not in parts or 'Part ' in text.split('summary', 1)[1][:200] or 'one of the parts' in text:
                continue
            entry = parts[m.group(1)]
            note = note_for(details, entry.get('product') or entry['name'])
            if note:
                path.write_text(text.replace('summary "', f'summary "{_text(note)} ', 1), encoding='utf-8', newline='\n')
        head = details['header']
        for path in folder.glob('*.mt'):
            text = path.read_text(encoding='utf-8')
            if 'Exported from' in text:
                continue
            origin = head['preprocessor'] or head['originating_system']
            details_text = [f'from {origin}' if origin else '', f"on {head['time'][:10]}" if head['time'] else '',
                            f"as {head['schema'].split()[0]}" if head['schema'].strip() else '']
            if any(details_text):
                note = _text('Exported ' + ' '.join(part for part in details_text if part) + '.')
                path.write_text(text.replace('summary "', f'summary "{note} ', 1), encoding='utf-8', newline='\n')
    print(f"{len(details['products'])} products, {len(details['instances'])} instances, {len(details['layers'])} layers, {details['colours']} colours")


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], '--patch' in sys.argv)
