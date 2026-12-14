"""Presentation shot lists (View > Render > Shots, Documents > Presentations).

A shot list belongs to one model and is a JSON file in its project's Presentations folder:
`User Library/<project>/Presentations/<Name>.shots.json`. Each shot keeps how the picture is made (look, tone,
highlighted bodies, background, size, samples) and its camera, so the same picture can be rendered again after the model
changes. The pictures themselves are rendered in the browser (WebGL) and saved beside the list, in
`Presentations/<Name>/<shot>.png`, ready to drop on a slide. Shot lists never enter the class catalog (they are not .mt).
"""
import base64
import json
import re
import time
from pathlib import Path

SUFFIX = '.shots.json'
IMAGE_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg'}
SHOT_KEYS = {'id', 'name', 'look', 'tone', 'highlight', 'background', 'environment', 'exposure', 'shadows', 'edges', 'denoise', 'bounces',
             'size', 'width', 'height', 'samples', 'format', 'camera'}
MAX_SHOTS = 200


def _root(root):
    return Path(root).resolve()


def _inside(root, relative, suffixes):
    root = _root(root)
    if not relative or not isinstance(relative, str):
        raise ValueError('Name a file inside the library')
    path = (root / relative).resolve()
    if not path.is_relative_to(root / 'User Library') or not any(path.name.endswith(suffix) for suffix in suffixes):
        raise ValueError('That is not a presentation file inside User Library')
    return root, path


def presentation_folder(model_path):
    """The Presentations folder of the model's project (User Library/<project>/Presentations)."""
    parts = Path(model_path or '').parts
    if len(parts) >= 3 and parts[0] == 'User Library':
        return Path(parts[0], parts[1], 'Presentations')
    return Path('User Library', 'Presentations')


def _safe_name(text, fallback='Shot'):
    name = re.sub(r'[^A-Za-z0-9 _-]+', '', str(text or '')).strip()[:60]
    return name or fallback


def _clean_shot(shot, index):
    if not isinstance(shot, dict):
        raise ValueError('Each shot must be an object')
    clean = {key: value for key, value in shot.items() if key in SHOT_KEYS}
    clean['id'] = _safe_name(clean.get('id') or f'shot{index + 1}', f'shot{index + 1}').replace(' ', '_')
    clean['name'] = str(clean.get('name') or f'Shot {index + 1}')[:80]
    if not isinstance(clean.get('highlight', []), list):
        raise ValueError('A shot\'s highlight must be a list of body ids')
    camera = clean.get('camera')
    if camera is not None:
        if not isinstance(camera, dict):
            raise ValueError('A shot\'s camera must be an object')
        for key in ('position', 'target', 'up'):
            if key in camera and (not isinstance(camera[key], list) or len(camera[key]) != 3 or not all(isinstance(v, (int, float)) for v in camera[key])):
                raise ValueError(f'A shot\'s camera {key} must be three numbers')
    return clean


def _images(root, list_path):
    folder = list_path.with_name(list_path.name[:-len(SUFFIX)])
    found = {}
    if folder.is_dir():
        for file in folder.iterdir():
            if file.suffix.lower() in IMAGE_TYPES:
                found[file.stem] = {'path': file.relative_to(root).as_posix(), 'modified': int(file.stat().st_mtime)}
    return folder, found


def _read(root, path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'{path.name} is not a shot list')
    folder, images = _images(root, path)
    shots = data.get('shots') if isinstance(data.get('shots'), list) else []
    return {'path': path.relative_to(root).as_posix(), 'name': path.name[:-len(SUFFIX)], 'model': data.get('model', ''), 'title': data.get('title', ''),
            'shots': shots, 'images': images, 'folder': folder.relative_to(root).as_posix(), 'modified': int(path.stat().st_mtime)}


def list_presentations(root, model_path=None, project=None):
    """Every shot list in the project (of the model, or named), newest first; all of User Library when neither is given."""
    root = _root(root)
    if model_path:
        bases = [root / presentation_folder(model_path)]
    elif project:
        bases = [root / 'User Library' / _safe_name(project, '') / 'Presentations']
    else:   # only the Presentations folders: never a walk of the whole library
        bases = [root / 'User Library' / 'Presentations', *(root / 'User Library').glob('*/Presentations')]
    rows = []
    for base in bases:
        if not base.is_dir():
            continue
        for path in base.glob(f'*{SUFFIX}'):
            try:
                rows.append(_read(root, path))
            except (OSError, ValueError, json.JSONDecodeError) as error:
                rows.append({'path': path.relative_to(root).as_posix(), 'name': path.name[:-len(SUFFIX)], 'error': str(error), 'shots': [], 'images': {}})
    rows.sort(key=lambda row: -row.get('modified', 0))
    return rows


def load_presentation(root, path):
    root, file = _inside(root, path, (SUFFIX,))
    return _read(root, file)


def save_presentation(root, model_path, shots, path=None, title=''):
    """Write a model's shot list; with no path, the model's default list (<Model>.shots.json in its project's Presentations)."""
    root = _root(root)
    if not isinstance(shots, list) or len(shots) > MAX_SHOTS:
        raise ValueError(f'Shots must be a list of at most {MAX_SHOTS}')
    if not model_path or not (root / model_path).resolve().is_relative_to(root / 'User Library'):
        raise ValueError('A shot list belongs to a model in User Library')
    if path:
        _, file = _inside(root, path, (SUFFIX,))
    else:
        file = root / presentation_folder(model_path) / f'{Path(model_path).stem}{SUFFIX}'
    clean = [_clean_shot(shot, index) for index, shot in enumerate(shots)]
    ids = [shot['id'] for shot in clean]
    if len(set(ids)) != len(ids):
        raise ValueError('Two shots have the same id')
    file.parent.mkdir(parents=True, exist_ok=True)
    data = {'kind': 'MT shot list', 'version': 1, 'model': model_path, 'title': str(title or '')[:120], 'saved': time.strftime('%Y-%m-%dT%H:%M:%S'), 'shots': clean}
    file.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    return _read(root, file)


def save_image(root, path, shot_id, data, fmt='png'):
    """Save one rendered shot (base64 or a data: URL) beside its list, as Presentations/<list>/<shot id>.<png|jpg>."""
    root, file = _inside(root, path, (SUFFIX,))
    suffix = '.jpg' if fmt in ('jpg', 'jpeg') else '.png'
    text = str(data or '')
    if text.startswith('data:'):
        text = text.split(',', 1)[1] if ',' in text else ''
    raw = base64.b64decode(text, validate=True)
    magic = b'\x89PNG' if suffix == '.png' else b'\xff\xd8'
    if not raw.startswith(magic):
        raise ValueError(f'The picture is not a {suffix[1:].upper()} image')
    folder, _ = _images(root, file)
    folder.mkdir(parents=True, exist_ok=True)
    name = _safe_name(shot_id, 'shot').replace(' ', '_')
    for other in IMAGE_TYPES:   # one picture per shot: a JPEG replaces the PNG and the other way round
        stale = folder / f'{name}{other}'
        if other != suffix and stale.exists():
            stale.unlink()
    target = folder / f'{name}{suffix}'
    target.write_bytes(raw)
    return {'path': target.relative_to(root).as_posix(), 'bytes': len(raw)}


def image_file(root, path):
    root, file = _inside(root, path, tuple(IMAGE_TYPES))
    if file.parent.parent.name != 'Presentations' or not file.is_file():
        raise ValueError('Not a presentation picture')
    return file


def reveal_presentation(root, path):
    """Open a shot list's picture folder in the computer's file browser (the Studio runs on the same computer)."""
    import os
    import subprocess
    import sys
    root, file = _inside(root, path, (SUFFIX,))
    folder, _ = _images(root, file)
    folder = folder if folder.is_dir() else file.parent
    if sys.platform == 'win32':
        os.startfile(folder)      # noqa: S606 - a folder inside User Library, checked above
    else:
        subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(folder)])
    return {'opened': folder.relative_to(root).as_posix()}
