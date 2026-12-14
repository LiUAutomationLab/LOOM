"""Bring an outside file into the library: keep the raw file as it came, and write its MT translation beside it.

Which adapter reads the file is decided by its extension (adapters/registry.py). A file nothing reads is stored with a record of it
(level 0). The flow for every adapter is the same:

    raw file ─▶ adapter.translate ─▶ interpret (proposals) ─▶ verify (every quote must occur in the raw) ─▶ render ─▶ write_source

A proposal whose quote cannot be found in the raw file is dropped and counted. A thread of mail is one document: a second message of
the same thread is inserted into it, in date order, with the reviews already made left alone. Importing the same message again changes
nothing. All text from outside is written inside MT strings, so it is data and cannot run.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timezone
from pathlib import Path

from mtstudio.documents import interpret
from mtstudio.documents.adapters import registry
from mtstudio.documents.adapters.base import Outline, Raw
from mtstudio.documents.adapters.render import Anchors, mt, render_document
from mtstudio.documents.library import STANDARDS, USER, _projects, locked, read, safe_path, write_source

MAX_BYTES = 6_000_000
ORIGINS = ('internal', 'supplier', 'customer', 'external')
MODES = ('archive', 'link')
LEAF_KINDS = {'paragraph', 'item', 'table', 'requirement', 'decision'}


def _slug(text: str, limit: int = 60) -> str:
    return re.sub(r'[^A-Za-z0-9]+', '-', text).strip('-')[:limit] or 'document'


def _class_name(text: str) -> str:
    from mtstudio.language.mt_names import mt_name
    name = mt_name(text, style='pascal', prefix='Doc', max_len=63)      # "2024 report" -> Doc2024Report
    return 'Document' if name == 'Doc' else name


def _unique(folder: Path, name: str, data: bytes) -> str:
    """A file name that is free in `folder`: the same name when the file is identical, a hash prefix when it only shares the name."""
    target = folder / name
    if not target.exists() or hashlib.sha256(target.read_bytes()).digest() == hashlib.sha256(data).digest():
        return name
    return hashlib.sha1(data).hexdigest()[:8] + '-' + name


def verify_blocks(blocks: list, adapter, raw: Raw) -> tuple[int, int]:
    """Check every leaf block against the raw file. A proposal that does not verify is removed. Returns (proposals dropped, structure that did not verify)."""
    dropped = unverified = 0
    index = 0
    while index < len(blocks):
        block = blocks[index]
        if 'children' in block:
            a, b = verify_blocks(block['children'], adapter, raw)
            dropped, unverified = dropped + a, unverified + b
        elif block['kind'] in LEAF_KINDS:
            ok = adapter.verify(block, raw)
            if ok is False and block['kind'] in {'requirement', 'decision'}:
                del blocks[index]
                dropped += 1
                continue
            if ok is False:
                unverified += 1
        index += 1
    return dropped, unverified


def _find_thread(base: Path, key: str) -> Path | None:
    """The existing document in `base` whose source key is `key` (a mail thread), if any."""
    marker = f'key {mt(key)};'
    for path in sorted(base.glob('*/*.mt')) if base.is_dir() else []:
        try:
            head = path.read_text(encoding='utf-8-sig')[:6000]
        except OSError:
            continue
        if marker in head:
            return path
    return None


def _add_attachments(outline: Outline, folder: Path, written: list):
    """Store the attachments of a message beside the document and list them in the message."""
    if not outline.attachments:
        return
    target = next((block for block in outline.blocks if block['kind'] == 'message'), None)
    holder = target['children'] if target else outline.blocks
    for item in outline.attachments:
        directory = folder / 'attachments'
        directory.mkdir(parents=True, exist_ok=True)
        name = _unique(directory, item['name'], item['data'])
        if not (directory / name).exists():      # only what this import created is undone if it fails
            written.append(directory / name)
        (directory / name).write_bytes(item['data'])
        holder.append({'kind': 'attachment', 'name': item['name'], 'file': f'attachments/{name}', 'type': item['type'], 'bytes': len(item['data']),
                       'sha256': hashlib.sha256(item['data']).hexdigest(), 'locator': {}})


def import_file(root: Path, filename: str, data: bytes, *, project: str | None = None, origin: str = 'external', info: dict | None = None) -> dict:
    """Store `data` as the raw file and write its MT translation. `project` None puts it in the shared Standards collection."""
    root = Path(root).resolve()
    if not data or len(data) > MAX_BYTES:
        raise ValueError('Import a file of up to 6 MB.')
    if origin not in ORIGINS:
        raise ValueError(f'The origin is one of {", ".join(ORIGINS)}.')
    if project is not None and project not in _projects(root):
        raise ValueError('Choose a project from the User Library.')
    adapter = registry.find(filename) or registry.RECORD
    base = (root / USER / project / 'Documents' / 'inbox') if project else (root / STANDARDS)
    key = None
    try:
        key = adapter.identity(Raw(Path(filename).name, data))
    except Exception as error:   # a file the adapter cannot read at all is reported as such, not as a crash
        raise ValueError(f'{Path(filename).name} could not be read as {adapter.label.lower() or adapter.id}: {error}') from error
    existing = _find_thread(base, key) if key else None
    stem = _slug(Path(filename).stem)
    if existing is not None:
        folder = existing.parent
    else:
        folder, number = base / stem, 1
        from mtstudio.language.mt_names import case_clash
        while folder.exists() or case_clash(base, folder.name):      # a folder that differs only in case is the same one on Windows
            number += 1
            folder = base / f'{stem}-{number}'
    raw_dir = folder / adapter.raw_dir if adapter.raw_dir else folder
    native_name = re.sub(r'[^A-Za-z0-9._-]+', '_', Path(filename).name) or 'native'
    if raw_dir.is_dir():
        native_name = _unique(raw_dir, native_name, data)
    raw = Raw(native_name, data, {**(info or {})})
    outline = adapter.translate(raw)
    outline.container['origin'] = origin
    added = interpret.apply(outline.blocks, conversation=outline.container['profile'] == 'conv') if adapter.level >= 2 else 0
    dropped, unverified = verify_blocks(outline.blocks, adapter, raw)
    if adapter.level >= 2 and adapter.id in {'markdown', 'text'} and any(block_kind(outline.blocks, 'requirement')):
        outline.container.update(profile='norm', genre='specification')
    info_out = {'adapter': adapter.id, 'level': adapter.level, 'notes': list(outline.notes), 'skipped': dict(outline.skipped), 'proposals': added - dropped,
                'dropped_proposals': dropped, 'unverified': unverified, 'merged': False}

    written: list[Path] = []
    created = not existing
    try:
        folder.mkdir(parents=True, exist_ok=True)
        raw_dir.mkdir(parents=True, exist_ok=True)
        if not (raw_dir / native_name).exists():
            written.append(raw_dir / native_name)
        (raw_dir / native_name).write_bytes(data)
        _add_attachments(outline, folder, written)
        digest = hashlib.sha256(data).hexdigest()
        if existing is not None:
            relative = existing.relative_to(root).as_posix()
            with locked(root, relative):   # two replies to one thread arriving together are both added
                result = write_source(root, relative, adapter.extend(existing.read_text(encoding='utf-8-sig'), outline, raw))
            info_out['merged'] = True
        else:
            name = _class_name(outline.container['title'] if adapter.identity(raw) else stem)
            native = f'{adapter.raw_dir}/{native_name}' if adapter.raw_dir else native_name
            extra = {'system': (info or {}).get('system') or 'file', 'retrieved': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                     'uri': (info or {}).get('uri'), 'rights': (info or {}).get('rights')}
            source = render_document(name, outline, native=native, sha256=digest, mode='archive', pipeline=adapter.pipeline or adapter.id, extra_source=extra)
            relative = (folder / f'{name}.mt').relative_to(root).as_posix()
            safe_path(root, relative, must_exist=False)
            result = write_source(root, relative, source, create=True)
    except BaseException:
        for path in written:      # a merge into an existing thread leaves no stray raw file or attachment behind either
            path.unlink(missing_ok=True)
        if created:
            for directory in (folder / 'attachments', raw_dir, folder):
                try:
                    directory.rmdir()
                except OSError:
                    pass
        raise
    result['import'] = info_out
    return result


def block_kind(blocks: list, kind: str):
    """Yield True for every block of `kind` anywhere in the tree (used to decide whether an import is a specification)."""
    for block in blocks:
        if block['kind'] == kind:
            yield True
        yield from block_kind(block.get('children', []), kind)


def attach_link(root: Path, project: str | None, *, uri: str, title: str, system: str = '', origin: str = 'external', identifier: str = '', revision: str = 'snapshot',
                rights: str = '') -> dict:
    """A record of a document that stays where it is (mode link): its address, what it is, and no copy. Units come from citing it."""
    root = Path(root).resolve()
    if origin not in ORIGINS:
        raise ValueError(f'The origin is one of {", ".join(ORIGINS)}.')
    if not uri.strip() or not title.strip():
        raise ValueError('A linked document needs an address and a title.')
    if project is not None and project not in _projects(root):
        raise ValueError('Choose a project from the User Library.')
    base = (root / USER / project / 'Documents' / 'inbox') if project else (root / STANDARDS)
    folder, number = base / _slug(title), 1
    while folder.exists():
        number += 1
        folder = base / f'{_slug(title)}-{number}'
    outline = Outline(container={'id': identifier.strip() or 'LINK-' + _slug(title).upper()[:40], 'title': title.strip(), 'revision': revision, 'status': 'as-received', 'date': '',
                                 'profile': 'narr', 'genre': 'description', 'origin': origin, 'file': ''}, blocks=[],
                      summary=f'{title.strip()}: kept in {system or "its own system"}; this is a record of it, with no copy.')
    extra = {'system': system, 'uri': uri.strip(), 'retrieved': date.today().isoformat(), 'rights': rights}
    source = render_document(_class_name(title), outline, native=None, sha256=None, mode='link', pipeline='link', extra_source=extra)
    relative = (folder / f'{_class_name(title)}.mt').relative_to(root).as_posix()
    return write_source(root, relative, source, create=True)
