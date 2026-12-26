"""Drawings into the Chat: a PDF's pages as pictures, a drawing named by its path in a message, and building the part from one.

The Chat reads pictures (data URLs). A PDF is rendered page by page here (pymupdf), and a message that names a drawing on this computer
("build this C:\\...\\bracket.pdf") brings that file in as if it had been attached. `build` runs the drawing reader
(harness/spec_reader: the drawing into a part spec, checked on the kernel, up to three rounds of fixes) and writes the spec out as MT
for the open file, which the Chat then checks and proposes like any change: nothing is written until the person applies it."""
from __future__ import annotations

import base64
import re
import time
from pathlib import Path

DRAWING_TYPES = {'.pdf', '.png', '.jpg', '.jpeg', '.webp'}
MAX_BYTES = 25_000_000
MAX_PAGES = 3
LONG_SIDE = 2000   # px: the Chat's own limit for a picture (ui/src/chat/attachments.js)
# a path in a message: quoted, or a Windows / file:// path up to the drawing's extension (spaces allowed inside quotes only)
PATH_IN_TEXT = re.compile(r'"([^"\n]+\.(?:pdf|png|jpe?g|webp))"|\'([^\'\n]+\.(?:pdf|png|jpe?g|webp))\''
                          r'|((?:file:///?)?[A-Za-z]:[\\/][^\s"\'<>|]+\.(?:pdf|png|jpe?g|webp))', re.I)


def pdf_pages(raw: bytes, max_pages: int = MAX_PAGES, long_side: int = LONG_SIDE) -> list[str]:
    """The first pages of a PDF as PNG data URLs, each scaled so its long side is about `long_side` pixels."""
    try:
        import pymupdf
    except ImportError:   # an optional app feature (requirements.txt), absent after setup -SkipModels
        raise ValueError('Reading PDF drawings needs PyMuPDF, which is not installed: pip install pymupdf (or run setup again). '
                         'PNG, JPEG and WebP drawings work without it.') from None
    pages = []
    with pymupdf.open(stream=raw, filetype='pdf') as document:
        for page in list(document)[:max_pages]:
            zoom = long_side / max(page.rect.width, page.rect.height, 1)
            picture = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            pages.append('data:image/png;base64,' + base64.b64encode(picture.tobytes('png')).decode('ascii'))
    if not pages:
        raise ValueError('The PDF has no pages.')
    return pages


def file_pictures(path: Path) -> list[str]:
    """A drawing file as the pictures the Chat reads: a PDF's first pages, or the image itself."""
    suffix = path.suffix.lower()
    if suffix not in DRAWING_TYPES:
        raise ValueError(f'{path.name} is not a drawing the Chat reads (PDF, PNG, JPEG or WebP).')
    raw = path.read_bytes()
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError(f'{path.name} is empty or larger than {MAX_BYTES // 1_000_000} MB.')
    if suffix == '.pdf':
        return pdf_pages(raw)
    kind = 'jpeg' if suffix in ('.jpg', '.jpeg') else suffix[1:]
    return [f'data:image/{kind};base64,' + base64.b64encode(raw).decode('ascii')]


def named_drawings(message: str) -> list[Path]:
    """Drawing files on this computer that a message names by path and that exist."""
    found = []
    for match in PATH_IN_TEXT.finditer(message or ''):
        text = next(group for group in match.groups() if group)
        text = re.sub(r'^file:///?', '', text, flags=re.I)
        path = Path(text.replace('%20', ' '))
        if path.is_file() and path not in found:
            found.append(path)
    return found


def pictures_from_message(message: str, limit: int = MAX_PAGES) -> tuple[list[str], list[str]]:
    """(pictures, file names) for the drawings a message names: at most `limit` pictures in all."""
    pictures, names = [], []
    for path in named_drawings(message):
        if len(pictures) >= limit:
            break
        pictures += file_pictures(path)[:limit - len(pictures)]
        names.append(path.name)
    return pictures, names


def class_name(source: str, fallback: str = 'Part') -> str:
    """The MT class the open file declares (the built part keeps it, so the file still opens as itself)."""
    found = re.search(r'^\s*MT\s+([A-Za-z_]\w*)', source or '', re.M)
    return found.group(1) if found else fallback


def look_views(root, source_path: str, source: str, pictures: list, task: str, client=None, reader_model: str = '', agent_model: str = '') -> dict:
    """The reader model compares the drawing with the built part's Top, Front, Right and 3D views (harness/validator.look, which may ask for
    two more angles or a section): {'views': [{view, matches, difference}], 'problems': [...]} for the drawing card. The model never looked
    at these pictures before (the human test, 2026-12-11): they were for the person only."""
    from mtstudio.harness import model_answerer, validator
    from mtstudio.studio import studio_harness
    if client is None:
        status = studio_harness.reader_status(Path(root), reader_model or '', agent_model or '')
        if not status['ready']:
            return {'views': [], 'problems': [], 'error': status['note']}
        client = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=600, context=model_answerer.reading_context(status['endpoint'], status['model']))
    seen = validator.look(Path(root), source_path, task or 'Build the part in the drawing.', client, list(pictures or [])[:MAX_PAGES], source=source)
    return {'views': seen.get('views') or [], 'problems': seen.get('problems') or [], 'extra': seen.get('extra') or [],
            **({'error': seen['error']} if seen.get('error') else {}), 'model': getattr(client, 'model', '')}


CHAT_REREADS = 2   # the places the reader is sent back to, after its own rounds, per drawing build


def misreads(stored: dict) -> list[str]:
    """What the spec check says the reading got wrong and only the drawing can settle: a dimension that is not on the part, a view's size
    that the features do not have, or a part that does not fit the drawing's lines."""
    from mtstudio.harness.drawing_overlay import NOT_ON_THE_PAGE
    return [text for text in ((stored.get('check') or {}).get('issues') or [])
            if 'is not on the part' in text or text.startswith(NOT_ON_THE_PAGE) or re.match(r'The \w[\w -]* view is [\d.]+ mm in (width|height)', text)]


def settle_misreads(root, project: str, stored: dict, client, progress=lambda text, state='': None) -> dict:
    """Send the reader back to the drawing at each place its spec still disagrees with itself (spec_reader.reread: the place again, at
    full size), up to CHAT_REREADS times; a correction that builds is a new version of the spec. Before this the part was built and
    applied with those issues open (the clevis, 2026-12-11: three dimensions not on the part, a turned waist the drawing does not have)."""
    from mtstudio.harness import part_spec, spec_reader
    asked = set()
    for _ in range(CHAT_REREADS):
        open_ = [text for text in misreads(stored) if text.split(' (')[0] not in asked]
        if not open_:
            break
        # every open place in one look: two model calls per re-read, and one place at a time took minutes each (Problem 1.13, 2026-12-11);
        # one after another, never at once, because a correction rewrites the spec the next one reads
        batch = open_[:REREAD_BATCH]
        names = [text.split(':')[0][:120] for text in batch]
        about = names[0] if len(batch) == 1 else f'{len(batch)} places: ' + '; '.join(names)
        asked.update(text.split(' (')[0] for text in batch)
        issue = ' | '.join(batch) if len(batch) == 1 else ' '.join(f'({n}) {text}' for n, text in enumerate(batch, 1))
        progress(f'Looking at the drawing again: {about}')
        try:
            got = spec_reader.reread(root, project, about=about, question=issue, client=client, by=getattr(client, 'model', ''))
        except Exception as error:   # noqa: BLE001  (no re-read is the reading as it was, never a failed build)
            progress(f'Attempt to look again failed: {type(error).__name__}')
            break
        progress({'changed': f'Attempt {len(asked)}: the reader corrected {about}', 'stands': f'Attempt {len(asked)}: the reader keeps {about}',
                  'ambiguous': f'Attempt {len(asked)}: the drawing does not settle {about}: a question for you'}.get(got.get('verdict'),
                  f'Attempt {len(asked)}: nothing settled about {about}'))
        if got.get('verdict') in ('changed', 'ambiguous'):
            stored = part_spec.read(root, project) or stored
    return stored


def fit_as_look(fit: dict | None) -> dict | None:
    """The part laid over the drawing (drawing_overlay, no model) in the form of a feature look, for the card. None when it was not laid over."""
    if not fit:
        return None
    rows = [{'feature': f"{row['name']} view", 'built': row['loose'][0] if row['loose'] else 'every edge', 'drawing': 'no line there' if row['loose'] else 'on its lines',
             'matches': 'no' if row['loose'] else 'yes'} for row in fit['views']]
    views = [{'view': row['name'], 'matches': 'no' if row['loose'] else 'yes', 'difference': 'no line under ' + '; '.join(row['loose'][:3]) if row['loose'] else ''}
             for row in fit['views']]
    return {'views': views, 'features': rows,
            'problems': [f"{row['feature']}: the drawing has no line under {row['built']}" for row in rows if row['matches'] == 'no']}


REREAD_BATCH = 3   # places the reader looks at again in one re-read
LOOK_FIXES = 2   # rounds of: look at the built part feature by feature, read the drawing again where one differs, rebuild


def check_features(root, project: str, source_path: str, stored: dict, text: str, pictures: list, client, name: str, note_line: str,
                   progress=lambda text, state='': None) -> tuple[dict, str, dict | None]:
    """Build, look, correct: the reader compares the built part with the drawing feature by feature (validator.look: through or blind,
    which side, how many), and where one differs it is sent back to that place of the drawing (spec_reader.reread); a correction that
    builds becomes the spec and the part is built again. The clevis (2026-12-11) had every stated size right and still a blind pocket
    for a through slot and a notch on both sides for one: sizes alone cannot see that. -> (spec, MT text, the last look)."""
    from mtstudio.harness import part_spec, spec_mt, spec_reader, validator
    seen = None
    for round_ in range(1, LOOK_FIXES + 1):
        progress('Comparing the built part with the drawing, feature by feature')
        seen = validator.look(Path(root), source_path, 'Build the part in the drawing.', client, list(pictures)[:MAX_PAGES], source=text)
        wrong = [row for row in seen.get('features') or [] if row.get('matches') == 'no']
        if not wrong:
            progress('Attempt: every feature matches the drawing' if seen.get('features') else 'Attempt: the look gave no answer')
            break
        rows = wrong[:REREAD_BATCH]   # every differing feature in one look (two model calls), not one at a time
        about = '; '.join(str(row.get('feature') or 'a feature')[:80] for row in rows)[:200]
        progress(f'Attempt {round_}: {about} differs; looking at the drawing again')
        told = ' '.join(f"({n}) {row.get('feature') or 'A feature'}: built from the spec, the part has {row.get('built')}, but the drawing shows "
                        f"{row.get('drawing')}." for n, row in enumerate(rows, 1))
        try:
            got = spec_reader.reread(root, project, about=about, client=client, by=getattr(client, 'model', ''),
                                     question=told + ' Is the spec wrong there? If so, correct those features (through or blind, which side, '
                                                     'their sizes).')
        except Exception as error:   # noqa: BLE001  (no correction: the part as built, with the look's findings on the card)
            progress(f'Attempt {round_}: could not look again ({type(error).__name__})')
            break
        if got.get('verdict') != 'changed':
            progress(f"Attempt {round_}: the reader keeps {about} as it is")
            break
        stored = part_spec.read(root, project) or stored
        try:
            text = spec_mt.to_mt(stored, name, note_line, root=root)
        except part_spec.SpecError:
            break
        progress(f'Attempt {round_}: corrected {about} and built it again')
        seen = {**seen, 'stale': True}   # judged the part before this correction: the card looks again
    return stored, text, seen


def build(root, project: str, pictures: list[str], note: str, source: str, *, client=None, attempts: int = 1, emit=lambda event: None,
          reader_model: str = '', agent_model: str = '', source_path: str = '') -> dict:
    """Read the drawing into a part spec with the drawing reader, and write the spec out as MT for the open file.
    reader_model and agent_model are the person's Preferences > Assistant choices, which the panel sends with the message: without them the
    reader fell back to MT_AGENT_MODEL in .env, a model the person had not picked (the human test, 2026-12-11).
    -> {'ok', 'spec': {title, features, volume_mm3, issues}, 'source': MT text or None, 'model', 'problems'}."""
    from mtstudio.harness import model_answerer, part_spec, spec_mt, spec_reader
    from mtstudio.studio import studio_harness
    if not pictures:
        raise ValueError('Attach the drawing (a PDF or a picture), or name its file in the message.')
    if client is None:
        status = studio_harness.reader_status(Path(root), reader_model or '', agent_model or '')
        if not status['ready']:
            raise ValueError(status['note'])
        client = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=900, context=model_answerer.reading_context(status['endpoint'], status['model']))
    saved = [studio_harness.attachment_save(Path(root), project, f'chat-drawing-{number}.png', picture)['path']
             for number, picture in enumerate(pictures[:MAX_PAGES], 1)]
    reading = f'Reading the drawing with {getattr(client, "model", "the reader")} (a few minutes)'
    emit({'type': 'status', 'text': reading})
    rows = {'open': '', 'since': time.monotonic()}

    def progress(text: str, state: str = ''):   # each stage of the reading is its own row in the card: the header line alone kept only the latest
        emit({'type': 'status', 'text': text})
        if rows['open']:   # a finished stage says how long it took: 11 minutes with no times did not say where they went (Problem 1.13)
            emit({'type': 'step', 'skill': 'drawing_read', 'label': rows['open'], 'status': 'done', 'seconds': round(time.monotonic() - rows['since'])})
            rows['open'] = ''
        if state:   # the reading ended: nothing more runs
            return
        result = text.startswith(('Attempt ', 'After the closer look', 'No close-up'))   # what a round found: a finished row, not one at work
        emit({'type': 'step', 'skill': 'drawing_read', 'label': text, 'status': 'done' if result else 'running'})
        rows['open'], rows['since'] = ('' if result else text), time.monotonic()

    progress(reading)
    try:
        stored = spec_reader.read(root, project, attachments=saved, note=note or '', client=client, attempts=attempts, progress=progress)
    except Exception:
        if rows['open']:
            emit({'type': 'step', 'skill': 'drawing_read', 'label': rows['open'], 'status': 'error'})
        raise
    quick = spec_reader.quick_for(client)   # it stopped when its part fitted, checked against the drawing without a model: no more looks
    if not quick:
        stored = settle_misreads(root, project, stored, client, progress)
    found = stored.get('check') or {}
    geometry = found.get('geometry') or {}
    summary = {'title': stored.get('title') or '', 'features': len(stored.get('features') or []), 'issues': list(found.get('issues') or [])[:12],
               'volume_mm3': geometry.get('volume_mm3'), 'size_mm': geometry.get('size_mm'), 'stated_volume_mm3': (stored.get('stated') or {}).get('volume_mm3'),
               'checked': bool(found.get('ok'))}
    model = getattr(client, 'model', '')
    if not geometry:
        progress('The part spec is written', 'end')
        return {'ok': False, 'spec': summary, 'source': None, 'model': model,
                'problems': ['The part spec read from the drawing does not build: ' + '; '.join(summary['issues'][:4])]}
    note_line = f'Read from the drawing by {model} in the Chat' + (f": {summary['title']}" if summary['title'] else '')
    try:
        text = spec_mt.to_mt(stored, class_name(source), note_line, root=root)
    except part_spec.SpecError as error:
        progress('The part spec is written', 'end')
        return {'ok': False, 'spec': summary, 'source': None, 'model': model, 'problems': [str(error)]}
    seen = fit_as_look((stored.get('check') or {}).get('drawing_fit')) if quick else None
    if source_path and not quick:   # the built part against the drawing, feature by feature, before anyone sees it
        try:
            stored, text, seen = check_features(root, project, source_path, stored, text, pictures, client, class_name(source), note_line, progress)
        except Exception as error:   # noqa: BLE001  (no look is no finding: the part as read, and the card's own checks)
            seen = {'views': [], 'problems': [], 'features': [], 'error': f'{type(error).__name__}: {error}'[:300]}
    progress('The part spec is written', 'end')
    return {'ok': True, 'spec': summary, 'source': text, 'model': model, 'problems': [], 'stored': stored, **({'look': seen} if seen else {})}
