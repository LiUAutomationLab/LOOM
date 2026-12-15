"""The files behind a model (gap audit 2026-12-13): every file it reads, one zip of them (AS-161), who uses a part (AS-162), and a copy of a
design where chosen parts become new files (AS-163).

A model reads: the MT classes its code names, followed through those files; the files its code names by path (STEP, DXF, images, tables);
the user's rule tables (User Library/Specs) and the library's materials.json, which the kernel reads without being told to.
The classes that come with the app (Standard Library) are counted, and packed only when asked."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path

USER, STANDARD = 'User Library', 'Standard Library'
IMPORTED = 'materials_imported.json'
STRING = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
CONTRACT = re.compile(r'\binterface\s+([A-Za-z_]\w*)\s+contract\b')
VARIANT = re.compile(r'\.Variant_(?:[0-9a-f]{2})+$')      # a configuration of a class: the class's own file
MODULE = re.compile(r'\b(?:module|method|extends)\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)')
HEADER = re.compile(r'(?m)^(\s*MT\s+)([A-Za-z_]\w*)')
PACK_LIMIT = 500 * 1024 * 1024


def _code(text: str) -> str:
    from mtstudio.language.kg2_methods import _without_comments
    return _without_comments(text)


class Files:
    """The library's MT files by the name they are used by, each read once."""

    def __init__(self, root):
        from mtstudio.studio.workspace_cache import library_files, qualified_name
        self.root = Path(root).resolve()
        self.every = [row[0] for row in library_files(self.root)]
        self.by_name, self.contracts, self._texts = {}, None, {}
        for relative in self.every:
            if relative.endswith('.mt'):
                self.by_name.setdefault(qualified_name(relative), relative)

    def text(self, relative: str) -> str:
        if relative not in self._texts:
            from mtstudio.language.mt_source_document import read_source
            self._texts[relative] = read_source(self.root / relative)
        return self._texts[relative]

    def _contract(self, name: str):
        if self.contracts is None:
            self.contracts = {}
            for relative in self.every:
                if relative.endswith('.mt'):
                    for found in CONTRACT.findall(self.text(relative)):
                        self.contracts.setdefault(found, relative)
        return self.contracts.get(name)

    def reads(self, relative: str) -> tuple[set, set, set]:
        """(MT files, other files, what is named but not there) one MT file reads itself."""
        from mtstudio.studio.studio_server import mt_references
        code = _code(self.text(relative))
        classes, data, missing = set(), set(), set()
        for name in mt_references(code):
            found = self.by_name.get(name) or self.by_name.get(VARIANT.sub('', name))
            if found and found != relative:
                classes.add(found)
        for name in re.findall(r'\b(?:implements|interface)\s+([A-Za-z_]\w*)', code):
            found = self._contract(name)
            if found and found != relative:
                classes.add(found)
        missing |= {name for name in MODULE.findall(code) if name not in self.by_name and VARIANT.sub('', name) not in self.by_name}
        for literal in STRING.findall(code):
            name = literal.replace('\\\\', '/').replace('\\', '/')
            if not re.search(r'\.[A-Za-z0-9]{1,8}$', name) or len(name) > 300:
                continue
            path = (self.root / name).resolve()
            if not path.is_relative_to(self.root):      # a path outside the library cannot go along
                if re.match(r'(?:[A-Za-z]:)?/', name):
                    missing.add(name)
            elif path.is_file():
                (classes if path.suffix == '.mt' else data).add(path.relative_to(self.root).as_posix())
                beside = path.with_suffix('.json')      # the places of the copies in a STEP file of fasteners (ImportStepCopies), read with it
                if path.suffix.lower() in ('.step', '.stp') and beside.is_file():
                    data.add(beside.relative_to(self.root).as_posix())
            elif name.startswith((USER + '/', STANDARD + '/')):
                missing.add(name)
        beside = (self.root / relative).with_suffix('.knowledge')      # what the class says about itself
        if relative.startswith(USER + '/') and beside.is_file():
            data.add(beside.relative_to(self.root).as_posix())
        return classes, data, missing


def outside(root, project: str) -> list[str]:
    """The files of other projects that a project's models read: a copy of the project goes on using them where they are."""
    files, own = Files(root), f'{USER}/{project}/'
    found = {row['path'] for relative in files.every if relative.startswith(own) and relative.endswith('.mt') for row in files_of(root, relative, files=files)['files']}
    return sorted(path for path in found if path.startswith(USER + '/') and not path.startswith((own, USER + '/Specs/')))


def _check(root, relative) -> str:
    from mtstudio.studio.studio_library import source_path
    return source_path(Path(root).resolve(), str(relative or '')).relative_to(Path(root).resolve()).as_posix()


def files_of(root, source_path: str, *, standard: bool = False, drawings: bool = False, files: Files | None = None) -> dict:
    """Every file `source_path` reads: {files: [{path, kind, bytes, read_by}], missing: [{name, read_by}], standard: count}.
    `drawings`: also the drawings and documents that show any of its own parts."""
    files = files or Files(root)
    start = _check(root, source_path)
    readers: dict[str, list] = {start: []}
    missing: dict[str, list] = {}
    queue = [start]
    while queue:
        here = queue.pop()
        classes, data, gone = files.reads(here)
        for relative in sorted(classes):
            if relative not in readers:
                queue.append(relative)
            readers.setdefault(relative, []).append(here)
        for relative in sorted(data):
            readers.setdefault(relative, []).append(here)
        for name in sorted(gone):
            missing.setdefault(name, []).append(here)
        if not queue and drawings:
            drawings = False
            own = {row for row in readers if row.startswith(USER + '/') and row.endswith('.mt')}
            for relative in files.every:
                if relative.startswith(USER + '/') and relative.endswith('.mt') and relative not in readers and _shows(files, relative, own):
                    readers[relative] = []
                    queue.append(relative)
    for relative in files.every:      # what the kernel reads without being told to
        if relative.startswith(USER + '/Specs/') or relative == 'materials.json':
            readers.setdefault(relative, [])
    shipped = [path for path in readers if path.startswith(STANDARD + '/')]
    rows = []
    for path in sorted(readers, key=lambda path: (path != start, not path.endswith('.mt'), path)):
        if path.startswith(STANDARD + '/') and not standard:
            continue
        rows.append({'path': path, 'kind': _kind(files, path), 'bytes': (files.root / path).stat().st_size, 'read_by': sorted(set(readers[path]))})
    return {'source_path': start, 'files': rows, 'standard': len(shipped),
            'missing': [{'name': name, 'read_by': sorted(set(by))} for name, by in sorted(missing.items())]}


def _shows(files: Files, relative: str, own: set) -> bool:
    """Whether this file is a drawing or a document of one of `own`."""
    text = files.text(relative)
    if not re.search(r'\brole\s+(?:Drawing|Document)\b', text):
        return False
    classes, _, _ = files.reads(relative)
    return bool(classes & own)


def _kind(files: Files, path: str) -> str:
    if not path.endswith('.mt'):
        return 'rules and materials' if path == 'materials.json' or path.startswith(USER + '/Specs/') else 'file'
    if path.startswith(STANDARD + '/'):
        return 'app class'
    role = re.search(r'\brole\s+([A-Za-z]+)', files.text(path))
    if role and role[1] == 'Document' and re.search(r'\bprofile\s+draw\b', files.text(path)):
        return 'drawing'
    return role[1].lower() if role else 'part'


def pack(root, source_path: str, *, standard: bool = False, drawings: bool = False) -> tuple[bytes, str, dict]:
    """(zip, its file name, what is in it): every file the model reads at its place in the library, with the list as files.csv."""
    files = Files(root)
    found = files_of(root, source_path, standard=standard, drawings=drawings, files=files)
    total = sum(row['bytes'] for row in found['files'])
    if total > PACK_LIMIT:
        raise ValueError(f'The files are {total // 1024 ** 2} MB together, over the limit of {PACK_LIMIT // 1024 ** 2} MB')
    name = Path(found['source_path']).stem
    listed = io.StringIO()
    writer = csv.writer(listed)
    writer.writerow(['file', 'kind', 'bytes', 'read by'])
    writer.writerows([row['path'], row['kind'], row['bytes'], '; '.join(row['read_by'])] for row in found['files'])
    writer.writerows([row['name'], 'MISSING, not in this zip', '', '; '.join(row['read_by'])] for row in found['missing'])
    private = _private_materials(files, found)
    for material in private:
        writer.writerow([material, 'PRIVATE MATERIAL, not in this zip', '', ''])
    found['private_materials'] = private
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as package:
        for row in found['files']:
            package.write(files.root / row['path'], row['path'])
        package.writestr(f'{name} files.csv', listed.getvalue())
        package.writestr('README.txt', f'{name} from LOOM. Unzip into the model_library folder of another LOOM, then open {found["source_path"]}.\n'
                         'Check first that it has no project or materials.json of its own with the same name: unzipping replaces them.\n')
    return out.getvalue(), name + '_pack.zip', found


def _private_materials(files: Files, found: dict) -> list[str]:
    """Names of privately imported materials the model uses: that table may not be shared, so the person is told."""
    path = files.root / IMPORTED
    if not path.is_file():
        return []
    import json
    try:
        table = json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, OSError):
        return []
    if isinstance(table, dict) and isinstance(table.get('materials'), (dict, list)):
        table = table['materials']
    names = set(table) if isinstance(table, dict) else {str(row.get('name')) for row in table if isinstance(row, dict)} if isinstance(table, list) else set()
    used = {text for row in found['files'] if row['path'].endswith('.mt') for text in STRING.findall(files.text(row['path']))}
    return sorted(names & used)


def used_in(root, source_path: str) -> dict:
    """The files that use this one themselves, with how many times, and everything that uses those in turn (`through`)."""
    files = Files(root)
    start = _check(root, source_path)
    users: dict[str, set] = {}
    for relative in files.every:
        if relative.endswith('.mt') and not relative.startswith(STANDARD + '/'):
            classes, data, _ = files.reads(relative)
            for target in classes | data:
                users.setdefault(target, set()).add(relative)
    direct = users.get(start, set())
    seen, queue = set(direct) | {start}, list(direct)
    while queue:
        for relative in users.get(queue.pop(), ()):
            if relative not in seen:
                seen.add(relative)
                queue.append(relative)
    from mtstudio.studio.workspace_cache import qualified_name
    name = qualified_name(start)
    count = lambda relative: len(re.findall(rf'\bmodule\s+{re.escape(name)}\s+[A-Za-z_]', _code(files.text(relative))))
    row = lambda relative: {'path': relative, 'name': Path(relative).stem, 'kind': _kind(files, relative), 'project': Path(relative).parts[1] if len(Path(relative).parts) > 2 else ''}
    return {'source_path': start, 'used_in': [{**row(relative), 'times': count(relative)} for relative in sorted(direct)],
            'through': [row(relative) for relative in sorted(seen - direct - {start})]}


def copy_design(root, source_path: str, name: str, parts=None, project: str | None = None) -> dict:
    """A copy of an assembly under `name` where the ticked `parts` (paths) become new files and the others stay shared.
    A sub-assembly that holds a ticked part is copied too, or the copy would still show the old part. The geometry does not change.
    Writes nothing unless every new file can be written and reads well."""
    from mtstudio.language.mt_names import check_free_name, check_name
    from mtstudio.studio.studio_naming import check_new_name
    from mtstudio.studio.studio_source_editing import SOURCE_LOCK
    from mtstudio.studio.workspace_cache import qualified_name
    files = Files(root)
    start = _check(root, source_path)
    own_project = Path(start).parts[1] if start.startswith(USER + '/') and len(Path(start).parts) > 2 else None
    project = str(project or own_project or '')
    if not project or not (files.root / USER / project).is_dir():
        raise ValueError(f'There is no project {project}' if project else 'Choose the project the copy goes in')
    check_name(name, 'name')
    found = files_of(root, start, files=files)
    own = {row['path']: row['read_by'] for row in found['files'] if row['path'].endswith('.mt')}
    if parts is not None and not isinstance(parts, list):
        raise ValueError('parts is a list of files, or leave it out to copy only the assembly itself')
    ticked = {_check(root, part) for part in parts or []} - {start}
    strange = sorted(ticked - set(own))
    if strange:
        raise ValueError(f'{Path(start).stem} does not use {strange[0]}')
    chosen, queue = {start, *ticked}, list(ticked)
    while queue:
        for reader in own[queue.pop()]:
            if reader not in chosen:
                chosen.add(reader)
                queue.append(reader)
    added = sorted(chosen - ticked - {start})
    target, taken = {}, {path.lower() for path in files.every}

    def free(folder, stem):
        here, count = stem, 1
        while f'{folder}/{here}.mt'.lower() in taken:
            count += 1
            here = f'{stem}_{count}'
        taken.add(f'{folder}/{here}.mt'.lower())
        return f'{folder}/{here}.mt'
    if f'{USER}/{project}/{name}.mt'.lower() in taken:
        raise ValueError(f'{name} exists already in {project}; nothing was written')
    target[start] = free(f'{USER}/{project}', name)
    for path in sorted(chosen - {start}):
        target[path] = free(f'{USER}/{project}/library', f'{name}_{Path(path).stem}')
    names = {qualified_name(old): qualified_name(new) for old, new in target.items()}
    pattern = re.compile(r'(?<![\w.])(?:' + '|'.join(re.escape(old) for old in sorted(names, key=len, reverse=True)) + r')(?![\w])')
    texts = {}
    for old, new in target.items():
        text = _rename_code(files.text(old), pattern, names)
        texts[new] = HEADER.sub(lambda hit: hit[1] + Path(new).stem, text, count=1)
    written = []
    with SOURCE_LOCK:
        for path in texts:
            check_new_name(files.root, path)
            check_free_name((files.root / path).parent, Path(path).name)
        try:
            for path, text in texts.items():
                goal = files.root / path
                goal.parent.mkdir(parents=True, exist_ok=True)
                with goal.open('x', encoding='utf-8', newline='') as handle:
                    handle.write(text)
                written.append(goal)
            from mtstudio.language.kg2_methods import parse_mt
            for goal in written:
                parse_mt(goal, files.root)
        except Exception:
            for goal in written:
                goal.unlink(missing_ok=True)
            raise
    shared = sorted(path for path in own if path not in chosen)
    words = f'Copied {Path(start).stem} as {name}: {len(target)} new file{"s" if len(target) != 1 else ""}, {len(shared)} shared with the original'
    if added:
        words += f'. Also copied, because they hold a chosen part: {", ".join(Path(path).stem for path in added)}'
    return {'source_path': target[start], 'created': [{'from': old, 'path': new} for old, new in sorted(target.items())], 'added': added, 'shared': shared, 'done': words}


def _rename_code(text: str, pattern, names: dict) -> str:
    """The class names in the code renamed; words in quotes and comments stay."""
    spans = re.compile(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*|/\*.*?\*/', re.S)
    out, at = [], 0
    for kept in spans.finditer(text):
        out += [pattern.sub(lambda hit: names[hit[0]], text[at:kept.start()]), kept[0]]
        at = kept.end()
    return ''.join(out) + pattern.sub(lambda hit: names[hit[0]], text[at:])
