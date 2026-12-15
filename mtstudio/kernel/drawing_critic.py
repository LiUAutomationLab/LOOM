"""A local vision model looks at the sheet and advises on its layout (MT_DRAWINGS.md section 9, agents).

The model is a critic, never an author:

1. the sheet is rasterised to a PNG from its display list (PIL; the checker's findings are numbered in red on it);
2. the model answers in a fixed JSON shape with fixes taken from a closed list (`FIXES`), never with numbers or geometry;
3. every suggested fix is turned into an edit of the drawing source, applied to a copy, and the copy is drawn and
   measured by the deterministic layout checker (`drawing_layout`). Only an edit that lowers the layout score is
   offered, so a model that talks nonsense cannot make a sheet worse.

The default model is `qwen3-vl:8b-instruct` on the local Ollama server; nothing leaves the computer.
"""
import base64
import io
import json
import math
import os
import urllib.error
import urllib.request

from mtstudio.kernel.drawing_sheet import dash_pattern

DEFAULT_MODEL = os.environ.get('MT_VISION_MODEL', 'qwen3-vl:8b-instruct')
DEFAULT_URL = os.environ.get('MT_OLLAMA_URL', 'http://127.0.0.1:11434')
FIXES = ('increase_view_spacing', 'use_larger_sheet', 'drop_isometric', 'smaller_scale', 'none')
CAP_HEIGHT = 0.716                 # capital height as a share of the font size (Helvetica, as the PDF and SVG writers)


# ---------------------------------------------------------------- rasterising
def _font(pixels):
    from PIL import ImageFont
    for name in ('arial.ttf', 'Arial.ttf', 'DejaVuSans.ttf', 'LiberationSans-Regular.ttf'):
        try:
            return ImageFont.truetype(name, max(6, round(pixels)))
        except OSError:
            continue
    return ImageFont.load_default()


def _dashed(draw, points, on_off, width, fill='black'):
    pattern = list(on_off)
    i, remaining, drawing = 0, pattern[0], True
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1e-9:
            continue
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        position = 0.0
        while position < length - 1e-9:
            step = min(remaining, length - position)
            if drawing:
                draw.line([(x0 + ux * position, y0 + uy * position), (x0 + ux * (position + step), y0 + uy * (position + step))], fill=fill, width=width)
            position += step
            remaining -= step
            if remaining <= 1e-9:
                i = (i + 1) % len(pattern)
                remaining, drawing = pattern[i], not drawing


def rasterize(sheet, findings=(), max_px=2000):
    """The sheet as a PIL image (white paper, black ink), with the layout findings numbered in red."""
    from PIL import Image, ImageDraw
    width_mm, height_mm = sheet['width'], sheet['height']
    k = min(8.0, max_px / max(width_mm, height_mm))              # pixels per mm
    image = Image.new('RGB', (round(width_mm * k), round(height_mm * k)), 'white')
    draw = ImageDraw.Draw(image)
    narrow = sheet['line_group'][1]
    to_px = lambda p: (p[0] * k, (height_mm - p[1]) * k)
    for item in sheet['items']:
        kind = item['kind']
        if kind == 'polyline':
            pts = [to_px(p) for p in item['points']]
            if item.get('closed') and len(pts) > 2:
                pts.append(pts[0])
            width = max(1, round(item['width'] * k))
            pattern = dash_pattern(item.get('line_type'), narrow)
            if pattern:
                _dashed(draw, pts, [d * k for d in pattern], width)
            else:
                draw.line(pts, fill='black', width=width, joint='curve')
        elif kind == 'circle':
            cx, cy = to_px(item['centre'])
            r = item['radius'] * k
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline='black', width=max(1, round(item['width'] * k)))
        elif kind == 'polygon':
            draw.polygon([to_px(p) for p in item['points']], fill='black')
        elif kind == 'text':
            font = _font(item['size'] / CAP_HEIGHT * k)
            x, y = to_px(item['position'])
            anchor = {'start': 'l', 'middle': 'm', 'end': 'r'}[item['anchor']] + 's'
            if not item.get('rotate'):
                draw.text((x, y), item['text'], font=font, fill='black', anchor=anchor)
            else:                       # turned 90 degrees counter-clockwise: drawn flat, rotated, and pasted at the anchor
                left, top, right, bottom = draw.textbbox((0, 0), item['text'], font=font, anchor='ls')   # top is above the baseline (negative)
                pad = 3
                w, h = (right - left) + 2 * pad, (bottom - top) + 2 * pad
                tile = Image.new('RGBA', (w, h), (255, 255, 255, 0))
                ImageDraw.Draw(tile).text((pad - left, pad - top), item['text'], font=font, fill='black', anchor='ls')
                turned = tile.rotate(90, expand=True)                      # counter-clockwise: tile point (x, y) lands at (y, w - x)
                ax = pad - left + {'l': 0, 'm': (right - left) / 2, 'r': right - left}[anchor[0]]
                ay = pad - top
                image.paste(turned, (round(x - ay), round(y - (w - ax))), turned)
    if findings:
        mark = _font(max(14, 4.5 * k))
        for number, finding in enumerate(findings, 1):
            cx, cy = to_px(finding['at'])
            r = max(9, 3.0 * k)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(220, 30, 30), width=3)
            draw.text((cx, cy), str(number), font=mark, fill=(220, 30, 30), anchor='mm')
    return image


def png_bytes(image):
    out = io.BytesIO()
    image.save(out, format='PNG', optimize=True)
    return out.getvalue()


# ---------------------------------------------------------------- the model
SYSTEM = ('You are a mechanical drafting checker. You are shown one engineering drawing sheet (ISO frame, views, dimensions, '
          'a title block at the bottom right). Judge only the LAYOUT: spacing, overlapping, crowding, and whether the '
          'dimensions, views and notes are placed so that everything can be read. Never invent or change dimensions. '
          'Answer only with JSON.')


def _prompt(sheet, findings):
    views = ', '.join(f'{name} ({round(r[2] - r[0])} x {round(r[3] - r[1])} mm)' for name, r in sheet['views'].items())
    listing = '\n'.join(f'{n}. [{f["severity"]}] {f["message"]}' for n, f in enumerate(findings[:12], 1)) or 'none'
    return (f'Sheet {sheet["size"]} {sheet["orientation"]}, scale {sheet["scale_label"]}, {sheet["projection"]}-angle projection. '
            f'Views on the sheet: {views}.\n'
            f'An automatic checker measured these layout problems (numbered in red on the picture):\n{listing}\n\n'
            'Look at the picture. Reply with JSON of exactly this shape:\n'
            '{"overall": "good" | "crowded" | "problems",\n'
            ' "summary": "<one sentence on how readable the sheet is>",\n'
            ' "issues": [{"where": "<region of the sheet>", "problem": "<what is wrong>", '
            '"fix": "increase_view_spacing" | "use_larger_sheet" | "drop_isometric" | "smaller_scale" | "none"}],\n'
            ' "good": "<what already reads well>"}\n'
            'At most 6 issues. Use "none" for a problem none of the fixes can solve.')


def ask(sheet, findings, model=DEFAULT_MODEL, url=DEFAULT_URL, timeout=240):
    """Ask the local vision model about the sheet. Returns the critique dict; raises RuntimeError when the server or the
    model is unavailable, with a message that says what to do."""
    image = rasterize(sheet, findings[:12])
    body = {'model': model, 'stream': False, 'format': 'json', 'options': {'temperature': 0.1, 'num_ctx': 8192},
            'messages': [{'role': 'system', 'content': SYSTEM},
                         {'role': 'user', 'content': _prompt(sheet, findings), 'images': [base64.b64encode(png_bytes(image)).decode()]}]}
    request = urllib.request.Request(url.rstrip('/') + '/api/chat', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            reply = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        detail = error.read().decode('utf-8', 'replace')[:200]
        if error.code == 404:
            raise RuntimeError(f'The model {model} is not installed on {url}. Install it with: ollama pull {model}') from error
        raise RuntimeError(f'The model server answered {error.code}: {detail}') from error
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        raise RuntimeError(f'No local model server at {url} ({getattr(error, "reason", error)}). Start Ollama and try again.') from error
    return parse_critique(reply.get('message', {}).get('content', ''), model)


def parse_critique(text, model=DEFAULT_MODEL):
    """The model's JSON, reduced to the allowed shape: unknown fixes become 'none', long texts are cut, bad JSON is an
    empty critique that says so."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        start, end = (text or '').find('{'), (text or '').rfind('}')
        try:
            data = json.loads(text[start:end + 1]) if 0 <= start < end else {}
        except ValueError:
            data = {}
    if not isinstance(data, dict):
        data = {}
    overall = data.get('overall') if data.get('overall') in ('good', 'crowded', 'problems') else 'unknown'
    issues = []
    for row in data.get('issues') or []:
        if not isinstance(row, dict):
            continue
        fix = row.get('fix') if row.get('fix') in FIXES else 'none'
        issues.append({'where': str(row.get('where', ''))[:120], 'problem': str(row.get('problem', ''))[:240], 'fix': fix})
    return {'model': model, 'overall': overall, 'summary': str(data.get('summary', ''))[:300], 'good': str(data.get('good', ''))[:240],
            'issues': issues[:6], 'understood': bool(data)}


# ---------------------------------------------------------------- fixes the checker can verify
def next_paper(size):
    from mtstudio.kernel.drawing_standards import papers
    series = papers(size)
    return series[series.index(size) + 1] if size in series[:-1] else None


def edits_for(critique, sheet):
    """The drawing-source edits the model's fixes stand for (each once): [{'fix', 'block', 'key', 'value', 'label'}]."""
    edits, seen = [], set()
    for issue in critique['issues']:
        fix = issue['fix']
        if fix in seen or fix == 'none':
            continue
        seen.add(fix)
        if fix == 'increase_view_spacing':
            value = round(min(2.5, (sheet.get('spacing') or 1.0) * 1.4), 2)
            edits.append({'fix': fix, 'block': 'sheet', 'key': 'spacing', 'value': str(value), 'label': f'More room between the views (spacing {value})'})
        elif fix == 'use_larger_sheet' and next_paper(sheet['size']):
            paper = next_paper(sheet['size'])
            edits.append({'fix': fix, 'block': 'sheet', 'key': 'size', 'value': paper, 'label': f'A larger sheet ({paper})'})
        elif fix == 'drop_isometric' and any(name for name in sheet['views'] if name.lower().startswith('iso') or name == 'iso' or name == 'V4'):
            edits.append({'fix': fix, 'block': 'sheet', 'key': 'iso', 'value': 'off', 'label': 'Leave out the isometric view'})
        elif fix == 'smaller_scale':
            edits.append({'fix': fix, 'block': 'sheet', 'key': 'scale', 'value': _smaller_scale(sheet), 'label': f'The next smaller standard scale ({_smaller_scale(sheet)})'})
    return edits


def _smaller_scale(sheet):
    from mtstudio.kernel.drawing_sheet import STANDARD_SCALES, scale_label
    smaller = [s for s in STANDARD_SCALES if s < sheet['scale']]
    return scale_label(smaller[0]) if smaller else sheet['scale_label']
