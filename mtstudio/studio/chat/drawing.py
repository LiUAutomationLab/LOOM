"""Drawings into the Chat: a PDF's pages as pictures, a drawing named by its path in a message, and building the part from one.

The Chat reads pictures (data URLs). A PDF is rendered page by page here (pymupdf), and a message that names a drawing on this computer
("build this C:\\...\\PracticeProblems_4_10_ENG.pdf") brings that file in as if it had been attached. `build` runs the drawing reader
(harness/spec_reader: the drawing into a part spec, checked on the kernel, up to three rounds of fixes) and writes the spec out as MT
for the open file, which the Chat then checks and proposes like any change: nothing is written until the person applies it."""
from __future__ import annotations

import base64
import re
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


def build(root, project: str, pictures: list[str], note: str, source: str, *, client=None, attempts: int = 1, emit=lambda event: None) -> dict:
    """Read the drawing into a part spec with the drawing reader, and write the spec out as MT for the open file.
    -> {'ok', 'spec': {title, features, volume_mm3, issues}, 'source': MT text or None, 'model', 'problems'}."""
    from mtstudio.harness import model_answerer, part_spec, spec_mt, spec_reader
    from mtstudio.studio import studio_harness
    if not pictures:
        raise ValueError('Attach the drawing (a PDF or a picture), or name its file in the message.')
    if client is None:
        status = studio_harness.reader_status(Path(root))
        if not status['ready']:
            raise ValueError(status['note'])
        client = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=900, context=32768)
    saved = [studio_harness.attachment_save(Path(root), project, f'chat-drawing-{number}.png', picture)['path']
             for number, picture in enumerate(pictures[:MAX_PAGES], 1)]
    emit({'type': 'status', 'text': f'Reading the drawing with {getattr(client, "model", "the reader")} (a few minutes)'})
    stored = spec_reader.read(root, project, attachments=saved, note=note or '', client=client, attempts=attempts,
                            progress=lambda text: emit({'type': 'status', 'text': text}))
    found = stored.get('check') or {}
    geometry = found.get('geometry') or {}
    summary = {'title': stored.get('title') or '', 'features': len(stored.get('features') or []), 'issues': list(found.get('issues') or [])[:12],
               'volume_mm3': geometry.get('volume_mm3'), 'size_mm': geometry.get('size_mm'), 'stated_volume_mm3': (stored.get('stated') or {}).get('volume_mm3'),
               'checked': bool(found.get('ok'))}
    model = getattr(client, 'model', '')
    if not geometry:
        return {'ok': False, 'spec': summary, 'source': None, 'model': model,
                'problems': ['The part spec read from the drawing does not build: ' + '; '.join(summary['issues'][:4])]}
    note_line = f'Read from the drawing by {model} in the Chat' + (f": {summary['title']}" if summary['title'] else '')
    try:
        text = spec_mt.to_mt(stored, class_name(source), note_line, root=root)
    except part_spec.SpecError as error:
        return {'ok': False, 'spec': summary, 'source': None, 'model': model, 'problems': [str(error)]}
    return {'ok': True, 'spec': summary, 'source': text, 'model': model, 'problems': [], 'stored': stored}
