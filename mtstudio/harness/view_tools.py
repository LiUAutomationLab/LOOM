"""The view tools (docs/harness/24): an agent looks through a model as a designer does in the 3D view. Read-only, so outside agents get
them over MCP as well as Studio's own agents.

    view_look   set up the view of a model (or the open draft): from which side or angle, fitted to an item, what is hidden, shown alone or
                highlighted, a section cut, the model's paths and marked points drawn on top. Returns the picture.
    view_move   move that view: orbit, pan, zoom (towards a pixel), fit an item. Returns the new picture.
    view_pick   what a pixel of the last picture shows: the body, its face, the point on it in mm and the face's normal.

Each picture comes with what it shows (the bodies in view with their share of the picture and their box on it, the paths numbered P1, P2 ...
as drawn, with start, end and length), the camera, and an X/Y/Z triad in the corner. The build is kept between calls and made again only when
the model or draft changes. Pictures are drawn on the server (view_render.py), not in a person's window.
"""
from __future__ import annotations

import base64
import math
import time
from pathlib import Path

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

SIDES = ('iso', 'front', 'back', 'left', 'right', 'top', 'bottom')
AXES = {'x': (1.0, 0.0, 0.0), 'y': (0.0, 1.0, 0.0), 'z': (0.0, 0.0, 1.0)}


def _scene(context: ToolContext, source_path: str) -> dict:
    """The view state for a model: its build (made again only when the model changed), camera and display settings."""
    from mtstudio.harness import studio_tools, view_render
    last = context.state.get('view')
    if not source_path and context.state.get('draft') is None and last:
        source_path = last['path']          # keep looking at the model of the last picture
    path, draft = studio_tools._target(context, source_path)
    if draft is not None:
        text, key = draft.source, ('draft', path, getattr(draft, 'revision', None), hash(draft.source))
    else:
        file = Path(context.root) / path
        text, key = None, ('file', path, file.stat().st_mtime_ns)
    state = context.state.get('view')
    if state and state['key'] == key:
        return state
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    if text is None:
        from mtstudio.language.mt_source_document import read_source
        text = read_source(Path(context.root) / path)
    built = evaluate_library_workspace(context.root, {'source_path': path, 'source': text})
    scene = view_render.scene_of(built.get('wireframe') or {})
    if not scene['bodies'] and not scene['paths']:
        raise ToolError(f'{path} built nothing to look at.', hint='studio_build says what it produced and the warnings it raised.')
    box = view_render.box_of(scene)
    old = state if state and state.get('path') == path else None
    state = {'key': key, 'path': path, 'draft': draft is not None, 'scene': scene, 'box': box,
             'camera': old['camera'] if old else view_render.Camera.from_view('iso', box),
             'settings': old['settings'] if old else {'hidden': (), 'only': (), 'highlight': (), 'section': None, 'paths': True, 'marks': []},
             'size': old['size'] if old else (800, 600), 'hits': None}
    context.state['view'] = state
    return state


def _known(state: dict, wanted, what: str) -> tuple:
    """The names given, each checked against the bodies and paths of the model."""
    from mtstudio.harness import view_render
    items = [str(name).strip() for name in (wanted if isinstance(wanted, (list, tuple)) else str(wanted or '').split(',')) if str(name).strip()]
    every = view_render.names(state['scene'])
    known = set(every['bodies']) | set(every['paths']) | {str(m.get('id')) for m in state['scene']['bodies']}
    unknown = [name for name in items if name not in known]
    if unknown:
        raise ToolError(f'{what}: no body or path called {", ".join(map(repr, unknown))}.',
                        hint='Bodies: ' + ', '.join(every['bodies'][:40]) + ('; paths: ' + ', '.join(every['paths'][:20]) if every['paths'] else ''))
    return tuple(items)


def _picture(context: ToolContext, state: dict, note: str = '') -> dict:
    from mtstudio.harness import view_render
    width, height = state['size']
    settings = state['settings']
    try:
        png, facts, hits = view_render.render(state['scene'], state['camera'], width=width, height=height, hidden=settings['hidden'],
                                              only=settings['only'], highlight=settings['highlight'], section=settings['section'],
                                              paths=settings['paths'], marks=settings['marks'])
    except ImportError as error:
        raise ToolError(f'Pictures need numpy and Pillow in the Studio\'s Python: {error}') from error
    state['hits'] = hits
    _publish(context, state, facts, note)
    data = {'source_path': state['path'], 'built': 'draft' if state['draft'] else 'file', **facts,
            'model_box_mm': [round(v * 1000, 3) for v in state['box']] if state['box'] else None,
            'shown': {key: (list(value) if isinstance(value, tuple) else value) for key, value in settings.items() if key != 'section'},
            **({'note': note} if note else {}),
            'image': {'mime': 'image/png', 'base64': base64.b64encode(png).decode('ascii')}}
    return result(data, [source('model', state['path'])])


def _marks(marks) -> list:
    """Points to mark, each "x, y, z" in mm (or [x, y, z]), in metres."""
    rows = marks.splitlines() if isinstance(marks, str) else list(marks or [])
    out = []
    for row in rows:
        values = row if isinstance(row, (list, tuple)) else str(row).replace(';', ',').split(',')
        try:
            numbers = [float(str(v).strip().removesuffix('mm').strip()) for v in values if str(v).strip()]
        except ValueError as error:
            raise ToolError(f'A mark is three numbers in mm, "x, y, z", not {row!r}.') from error
        if len(numbers) != 3:
            raise ToolError(f'A mark is three numbers in mm, "x, y, z", not {row!r}.')
        out.append([v / 1000 for v in numbers])
    return out


MAX_PATH_POINTS = 400     # points of one path sent to the window


def _ids(state: dict, names) -> list:
    """Mesh ids for body names (the window highlights by mesh id)."""
    wanted = set(names or ())
    return [str(m.get('id')) for m in state['scene']['bodies'] if m.get('label') in wanted or m.get('id') in wanted]


def _publish(context: ToolContext, state: dict, facts: dict, note: str) -> None:
    """The view just drawn, for the person's window (view_mirror): the window follows it while Follow agent is on."""
    try:
        from mtstudio.studio import view_mirror
    except ImportError:          # the harness without the Studio
        return
    settings = state['settings']
    paths = []
    for row in state['scene']['paths'][:40]:
        if row.get('id') in settings['hidden']:
            continue
        points = row['points']
        step = max(1, len(points) // MAX_PATH_POINTS)
        paths.append({'id': row.get('id'), 'points_mm': [[round(v * 1000, 3) for v in point] for point in points[::step]] + ([[round(v * 1000, 3) for v in points[-1]]] if (len(points) - 1) % step else [])})
    section = settings['section']
    view_mirror.publish({'source_path': state['path'], 'camera': facts['camera'], 'note': note or 'looking',
                         'highlight': _ids(state, settings['highlight']), 'hidden': _ids(state, settings['hidden']), 'only': _ids(state, settings['only']),
                         'section': section and {'normal': list(section['normal']), 'point_mm': [round(v * 1000, 3) for v in section['point_m']]},
                         'paths': paths if settings['paths'] else [], 'marks_mm': [[round(v * 1000, 3) for v in mark] for mark in settings['marks']]},
                        who=str(context.state.get('client_name') or ''))


def _direction(azimuth: float, elevation: float) -> tuple:
    """From the target towards the eye: azimuth in degrees from -Y (the front) turning towards +X (the right), elevation above the XY plane."""
    a, e = math.radians(azimuth), math.radians(elevation)
    return (math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e))


def _look(context: ToolContext, source_path='', side='', azimuth=30.0, elevation=20.0, fit='', zoom=1.0, width=800, height=600, hide='', only='',
          highlight='', section_axis='', section_at_mm='', section_flip=False, paths=True, marks=None):
    from mtstudio.harness import view_render
    state = _scene(context, source_path)
    settings = dict(state['settings'])
    settings['hidden'] = _known(state, hide, 'hide')
    settings['only'] = _known(state, only, 'only')
    settings['highlight'] = _known(state, highlight, 'highlight')
    settings['paths'] = bool(paths)
    settings['marks'] = _marks(marks)
    if section_axis:
        axis = str(section_axis).strip().lower()
        if axis not in AXES:
            raise ToolError(f'section_axis is x, y or z, not {section_axis!r}.', hint='Leave it empty for no section.')
        normal = tuple(-v if section_flip else v for v in AXES[axis])
        box = state['box']
        middle = [(box[n] + box[n + 3]) / 2 for n in range(3)]
        if str(section_at_mm).strip():
            try:
                middle['xyz'.index(axis)] = float(str(section_at_mm).strip().removesuffix('mm')) / 1000
            except ValueError as error:
                raise ToolError(f'section_at_mm is a number in mm, not {section_at_mm!r}.') from error
        settings['section'] = {'normal': normal, 'point_m': middle}
    else:
        settings['section'] = None
    state['settings'] = settings
    state['size'] = (max(64, min(int(width or 800), 1600)), max(64, min(int(height or 600), 1600)))
    camera = state['camera']
    if side == 'angle':
        camera = view_render.Camera(direction=_direction(float(azimuth or 0), float(elevation or 0)), up=(0.0, 0.0, 1.0)).fit_box(state['box'])
    elif side:
        if side not in SIDES:
            raise ToolError(f'side is one of {", ".join(SIDES)} or angle.', hint='angle uses azimuth and elevation in degrees.')
        camera = view_render.Camera.from_view(side, state['box'])
    names = settings['only'] or ()
    if fit:
        names = _known(state, fit, 'fit')
    if fit or side or settings['only']:
        box = view_render.box_of(state['scene'], names) or state['box']
        camera = camera.fit_box(box)
    if zoom and float(zoom) != 1.0:
        camera = camera.zoom(float(zoom))
    state['camera'] = camera
    said = [f'from the {side}' if side and side != 'angle' else f'from azimuth {float(azimuth):g}°, elevation {float(elevation):g}°' if side == 'angle' else '',
            f'at {fit}' if fit else '', f'highlighting {highlight}' if highlight else '', f'only {only}' if only else '',
            f'section across {section_axis.upper()}' if section_axis else '', f'{len(settings["marks"])} marks' if settings['marks'] else '']
    return _picture(context, state, ('looking ' if said[0] else 'looking: ') + ', '.join(part for part in said if part) if any(said) else 'looking')


def _move(context: ToolContext, source_path='', orbit_right=0.0, orbit_up=0.0, pan_right=0.0, pan_up=0.0, zoom=1.0, zoom_at_x=-1.0, zoom_at_y=-1.0, fit=''):
    from mtstudio.harness import view_render
    state = _scene(context, source_path)
    camera = state['camera']
    if fit:
        box = state['box'] if str(fit).strip().lower() in ('all', 'model', '*') else view_render.box_of(state['scene'], _known(state, fit, 'fit'))
        camera = camera.fit_box(box)
    if orbit_right or orbit_up:
        camera = camera.orbit(float(orbit_right or 0), float(orbit_up or 0))
    if pan_right or pan_up:
        camera = camera.pan(float(pan_right or 0), float(pan_up or 0))
    if zoom and float(zoom) != 1.0:
        factor = float(zoom)
        if factor <= 0:
            raise ToolError('zoom is a factor above 0: 2 comes twice as close, 0.5 goes twice as far.')
        if float(zoom_at_x) >= 0 and float(zoom_at_y) >= 0:     # the point under that pixel stays under it, as a mouse-wheel zoom does
            width, height = state['size']
            share_x, share_y = (float(zoom_at_x) - width / 2) / height, (height / 2 - float(zoom_at_y)) / height
            camera = camera.pan(share_x * (1 - 1 / factor), share_y * (1 - 1 / factor))
        camera = camera.zoom(factor)
    state['camera'] = camera
    said = [f'orbit {float(orbit_right):g}° right' if orbit_right else '', f'orbit {float(orbit_up):g}° up' if orbit_up else '',
            'pan' if pan_right or pan_up else '', f'zoom {float(zoom):g}x' if zoom and float(zoom) != 1.0 else '', f'fit {fit}' if fit else '']
    return _picture(context, state, ', '.join(part for part in said if part) or 'looking')


def _pick(context: ToolContext, x, y, source_path=''):
    from mtstudio.harness import view_render
    state = context.state.get('view')
    if not state or not state.get('hits'):
        raise ToolError('There is no picture to pick from yet.', hint='Call view_look first; view_pick reads its last picture.')
    if source_path and source_path.replace('\\', '/') != state['path']:
        raise ToolError(f'The last picture is of {state["path"]}, not {source_path}.', hint='Call view_look on that model first.')
    try:
        found = view_render.pick(state['scene'], state['camera'], state['hits'], float(x), float(y))
    except ValueError as error:
        raise ToolError(str(error)) from error
    return result({'source_path': state['path'], **found}, [source('model', state['path'])])


def _from_window(context: ToolContext, width=800, height=600):
    """The person's view: the model their window shows, its camera, what they selected, and the picture from that camera."""
    from mtstudio.harness import view_render
    from mtstudio.studio import view_mirror
    seen = view_mirror.window()
    if not seen:
        raise ToolError('The Studio window is not sharing its view.', hint='The person turns on Follow agent in the 3D view toolbar; the window then shares its camera and selection.')
    if not seen['source_path']:
        raise ToolError('The Studio window shows no model right now.')
    context.state.pop('view', None) if (context.state.get('view') or {}).get('path') != seen['source_path'] else None
    state = _scene(context, seen['source_path'])
    camera = seen['camera']
    state['camera'] = view_render.Camera(target=tuple(v / 1000 for v in camera['target_mm']), direction=tuple(camera['direction']),
                                         up=tuple(camera['up']), height=camera['height_mm'] / 1000)
    state['size'] = (max(64, min(int(width or 800), 1600)), max(64, min(int(height or 600), 1600)))
    selected = set(seen['selected'])
    names = [str(m.get('label') or m.get('id')) for m in state['scene']['bodies'] if str(m.get('id')) in selected or m.get('label') in selected]
    envelope = _picture(context, state, 'looking where the person looks')
    envelope['data'] = {**envelope['data'], 'selected': names, 'selected_ids': seen['selected'], 'window_seconds_ago': round(time.time() - seen['at'], 1)}
    return envelope


PATH = Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open, or to keep looking at the last one)', False)


def register_all() -> None:
    register(Tool('view.look', 'Look at a model', 'Set up the view of a model as in the 3D view and get its picture: from a side (iso, front, top ...) or an angle '
                  '(azimuth from the front towards the right, elevation above the ground plane), fitted to a body or path, some bodies hidden, '
                  'shown alone or highlighted, cut open by a section, and the model\'s paths (P1, P2 ...) and your marked points drawn on top. '
                  'The reply says which bodies are in view and where, and the start, end and length of each path. Changes nothing.',
                  (PATH, Param('side', 'string', 'Look from this side, or angle to use azimuth and elevation (empty keeps the current view)', False, enum=('',) + SIDES + ('angle',), default=''),
                   Param('azimuth', 'number', 'With side angle: degrees from the front (-Y) turning to the right (+X): 0 front, 90 right, 180 back', False, default=30),
                   Param('elevation', 'number', 'With side angle: degrees above the ground (XY) plane: 0 level, 90 straight down', False, default=20),
                   Param('fit', 'string', 'A body or path to fill the picture with (names joined by commas)', False, default=''),
                   Param('zoom', 'number', 'Closer by this factor after fitting (2 is twice as close)', False, default=1),
                   Param('hide', 'string', 'Bodies or paths to leave out, joined by commas', False, default=''),
                   Param('only', 'string', 'Draw only these bodies, joined by commas', False, default=''),
                   Param('highlight', 'string', 'Bodies to draw in a strong orange, joined by commas', False, default=''),
                   Param('section_axis', 'string', 'Cut the model open across this axis: x, y or z (empty for no cut)', False, enum=('', 'x', 'y', 'z'), default=''),
                   Param('section_at_mm', 'string', 'Where the cut is along that axis, in mm (empty: the middle of the model)', False, default=''),
                   Param('section_flip', 'boolean', 'Keep the other side of the cut', False, default=False),
                   Param('paths', 'boolean', 'Draw the model\'s paths and curves on top, numbered', False, default=True),
                   Param('marks', 'array', 'Points to mark, each "x, y, z" in mm (drawn as M1, M2 ...)', False, default=[]),
                   Param('width', 'integer', 'Picture width in pixels (64 to 1600)', False, default=800),
                   Param('height', 'integer', 'Picture height in pixels (64 to 1600)', False, default=600)),
                  _look, returns='{image, camera, in_view, paths, view_width_mm, model_box_mm}',
                  example='view_look(source_path="User Library/Table/SimpleTable.mt", side="angle", azimuth=30, elevation=20, highlight="leg1")'))
    register(Tool('view.move', 'Move the view', 'Move the last view as a designer does with the mouse, then get the new picture: orbit (degrees right about the up axis, '
                  'degrees up over the top), pan (shares of the picture height), zoom (a factor, towards a pixel when zoom_at_x and zoom_at_y are given, as the '
                  'wheel does) or fit a body or path ("all" for the whole model). Moves apply in that order. Changes nothing in the model.',
                  (PATH, Param('orbit_right', 'number', 'Degrees to turn the view to the right (negative: left)', False, default=0),
                   Param('orbit_up', 'number', 'Degrees to tilt the view up over the top (negative: from below)', False, default=0),
                   Param('pan_right', 'number', 'Slide the view right by this share of the picture height (0.5 = half a picture)', False, default=0),
                   Param('pan_up', 'number', 'Slide the view up by this share of the picture height', False, default=0),
                   Param('zoom', 'number', 'Closer by this factor (2 twice as close, 0.5 twice as far)', False, default=1),
                   Param('zoom_at_x', 'number', 'Zoom towards this pixel (x of the last picture; -1 for the middle)', False, default=-1),
                   Param('zoom_at_y', 'number', 'Zoom towards this pixel (y of the last picture; -1 for the middle)', False, default=-1),
                   Param('fit', 'string', 'Fill the picture with a body or path, or "all"', False, default='')),
                  _move, returns='{image, camera, in_view, paths}', example='view_move(orbit_right=45, zoom=2, zoom_at_x=520, zoom_at_y=240)'))
    register(Tool('view.pick', 'What is at a pixel', 'What a pixel of the last view_look or view_move picture shows: the body, its face number, the point on it in mm and '
                  'the way that face points, and the class that made the body. Use it to name what you see before changing it.',
                  (Param('x', 'number', 'Pixel from the left of the last picture'), Param('y', 'number', 'Pixel from the top of the last picture'), PATH),
                  _pick, returns='{body, face, point_mm, face_normal, class}', example='view_pick(x=412, y=288)'))

    register(Tool('view.from_window', "See the person's view", 'What the person sees in their Studio window: the model it shows, the picture from their camera, '
                  'and the bodies they selected. Use it when they say "this", "here" or "the selected face". Then view_move and view_pick work from that view. '
                  'Needs Follow agent turned on in their 3D view toolbar (it shares the window view). Changes nothing.',
                  (Param('width', 'integer', 'Picture width in pixels (64 to 1600)', False, default=800), Param('height', 'integer', 'Picture height in pixels (64 to 1600)', False, default=600)),
                  _from_window, returns='{image, camera, selected, in_view, paths}'))


register_all()
