"""Import supported CPACS wing and fuselage skeletons as parametric MT source."""

from __future__ import annotations

import json
import math
import re
from xml.etree import ElementTree as ET


def _tag(element: ET.Element) -> str:
    return element.tag.rsplit('}', 1)[-1]


def _child(element: ET.Element | None, name: str) -> ET.Element | None:
    return next((row for row in element if _tag(row) == name), None) if element is not None else None


def _children(element: ET.Element | None, name: str) -> list[ET.Element]:
    return [row for row in element if _tag(row) == name] if element is not None else []


def _path(element: ET.Element | None, *names: str) -> ET.Element | None:
    for name in names:
        element = _child(element, name)
    return element


def _text(element: ET.Element | None, default: str = '') -> str:
    return (element.text or '').strip() if element is not None else default


def _number(element: ET.Element | None, default: float = 0) -> float:
    if element is None or not _text(element):
        return default
    try:
        value = float(_text(element))
    except ValueError as exc:
        raise ValueError('CPACS contains a nonnumeric transformation or positioning') from exc
    if not math.isfinite(value):
        raise ValueError('CPACS contains a nonfinite number')
    return value


def _vector(element: ET.Element | None, default: float) -> tuple[float, float, float]:
    return tuple(_number(_child(element, axis), default) for axis in 'xyz')


def _transform(element: ET.Element, *, allow_zero_scale: bool = False,
               allow_rotation: bool = False) -> tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]]:
    transform = _child(element, 'transformation')
    translation = _child(transform, 'translation')
    if translation is not None and translation.get('refType', 'absLocal') != 'absLocal':
        raise ValueError('only absLocal CPACS translations are supported by the wireframe importer')
    rotation = _vector(_child(transform, 'rotation'), 0)
    if not allow_rotation and any(abs(value) > 1e-9 for value in rotation):
        raise ValueError('rotated component, section, or element transformations are not supported by the wireframe importer')
    scale = _vector(_child(transform, 'scaling'), 1)
    if any(value < 0 if allow_zero_scale else value <= 0 for value in scale):
        raise ValueError('negative or unsupported zero component, section, or element scaling')
    return _vector(translation, 0), scale, rotation


def _format(value: float) -> str:
    return format(value, '.12g')


def _length(value: float) -> str:
    return _format(value) + ' m'


def _angle(value: float) -> str:
    return _format(value) + ' deg'


def _sum_vectors(left: tuple[str, ...], right: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(b if a == '0 m' else a if b == '0 m' else f'({a}) + ({b})'
                 for a, b in zip(left, right))


def _scale_vector(vector: tuple[str, ...], scale: tuple[float, ...]) -> tuple[str, ...]:
    return tuple('0 m' if value == '0 m' else f'{_format(factor)} * ({value})'
                 for factor, value in zip(scale, vector))


def _rotate_vector(vector: tuple[str, ...], angles: tuple[str | None, ...]) -> tuple[str, ...]:
    # CPACS uses intrinsic X, Y, Z Euler rotations: R_x R_y R_z on column vectors.
    def component(a: str, b: str, angle: str, second_sign: int) -> str:
        terms = []
        if a != '0 m':
            terms.append(f'({a}) * cos({angle})')
        if b != '0 m':
            term = f'({b}) * sin({angle})'
            terms.append(('-' if second_sign < 0 else '+') + ' ' + term if terms else
                         ('-' if second_sign < 0 else '') + term)
        return ' '.join(terms) if terms else '0 m'

    x, y, z = vector
    if angles[2]:
        angle = angles[2]
        x, y = component(x, y, angle, -1), component(y, x, angle, 1)
    if angles[1]:
        angle = angles[1]
        x, z = component(x, z, angle, 1), component(z, x, angle, -1)
    if angles[0]:
        angle = angles[0]
        y, z = component(y, z, angle, -1), component(z, y, angle, 1)
    return x, y, z


def _profile_chords(root: ET.Element) -> dict[str, tuple[float, float]]:
    profiles = {}
    for profile in root.iter():
        if _tag(profile) != 'wingAirfoil' or not profile.get('uID'):
            continue
        raw = _text(_path(profile, 'pointList', 'x'))
        try:
            points = [float(value.strip()) for value in raw.replace(',', ';').split(';') if value.strip()]
        except ValueError as exc:
            raise ValueError('CPACS wing airfoil has invalid x coordinates') from exc
        if len(points) >= 2 and all(math.isfinite(value) for value in points):
            profiles[profile.get('uID')] = (min(points), max(points))
    return profiles


def _positioning(element: ET.Element) -> tuple[float, float, float]:
    return (_number(_child(element, 'length')),
            _number(_child(element, 'sweepAngle')),
            _number(_child(element, 'dihedralAngle')))


def _profile_coordinates(profile: ET.Element) -> dict[str, tuple[float, float, float]]:
    point_list = _child(profile, 'pointList')
    if point_list is not None:
        axes = []
        for axis in 'xyz':
            raw = _text(_child(point_list, axis))
            try:
                values = [float(value.strip()) for value in raw.replace(',', ';').split(';') if value.strip()]
            except ValueError as exc:
                raise ValueError('fuselage profile has invalid pointList coordinates') from exc
            axes.append(values)
        if not axes[0] or len(set(map(len, axes))) != 1 or not all(math.isfinite(value) for row in axes for value in row):
            raise ValueError('fuselage profile has incomplete pointList coordinates')
        points = list(zip(*axes))
        return {
            'top': max(points, key=lambda row: row[2]),
            'bottom': min(points, key=lambda row: row[2]),
            'right': max(points, key=lambda row: row[1]),
            'left': min(points, key=lambda row: row[1]),
        }
    standard = _child(profile, 'standardProfile')
    shape = _child(standard, 'superEllipse')
    rectangle = _child(standard, 'rectangle')
    if shape is None and rectangle is None:
        raise ValueError('fuselage profile needs a pointList, superEllipse, or rectangle')
    if rectangle is not None:
        ratio = _number(_child(rectangle, 'heightToWidthRatio'), 1)
        if ratio <= 0:
            raise ValueError('fuselage rectangle has invalid heightToWidthRatio')
        return {
            'top': (0, 0, ratio / 2),
            'bottom': (0, 0, -ratio / 2),
            'right': (0, 0.5, 0),
            'left': (0, -0.5, 0),
        }
    lower = _number(_child(shape, 'lowerHeightFraction'), 0.5)
    if not 0 < lower < 1:
        raise ValueError('fuselage superEllipse has invalid lowerHeightFraction')
    return {
        'top': (0, 0, 1 - lower),
        'bottom': (0, 0, -lower),
        'right': (0, 0.5, 0),
        'left': (0, -0.5, 0),
    }


def cpacs_wireframe_source(xml: str, class_name: str, source_name: str = 'aircraft.xml') -> dict:
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', class_name or ''):
        raise ValueError('Choose an MT class name using letters, digits, and underscores')
    if not isinstance(xml, str):
        raise ValueError('CPACS XML must be text')
    if re.search(r'<!\s*(DOCTYPE|ENTITY)\b', xml, re.I):
        raise ValueError('CPACS documents with DTD or entity declarations are not accepted')
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise ValueError(f'Invalid CPACS XML: {exc}') from exc
    if _tag(root) != 'cpacs':
        raise ValueError('Expected a CPACS XML document')
    model = _path(root, 'vehicles', 'aircraft', 'model')
    if model is None:
        raise ValueError('CPACS aircraft model was not found')
    wings = _children(_child(model, 'wings'), 'wing')
    fuselages = _children(_child(model, 'fuselages'), 'fuselage')
    if not wings and not fuselages:
        raise ValueError('No CPACS aircraft wings or fuselages were found')
    airfoils = _profile_chords(root)
    parameters: list[str] = []
    geometry: list[str] = []
    warnings: list[str] = []
    counts = {'wings': 0, 'fuselages': 0, 'points': 0, 'lines': 0}

    def parameter(kind: str, name: str, default: float):
        unit = _angle(default) if kind == 'Angle' else _length(default)
        parameters.append(f'    parameter {kind} {name} default {unit};')
        return f'configuration.{name}'

    def rotation_parameters(name: str, values: tuple[float, ...]) -> tuple[str | None, ...]:
        return tuple(parameter('Angle', name + axis.upper(), value) if abs(value) > 1e-9 else None
                     for axis, value in zip('xyz', values))

    def point(name: str, method: str, bindings: dict[str, str], label: str):
        values = ' '.join(f'{key} = {value};' for key, value in bindings.items())
        geometry.append(f'    module Geometry.Points.{method} {name} {{ label {json.dumps(label)}; {values} }};')
        counts['points'] += 1

    def line(name: str, start: str, end: str):
        geometry.append(f'    module Geometry.Curves.TwoPointLine {name} {{ startPoint = geometry.{start}; endPoint = geometry.{end}; }};')
        counts['lines'] += 1

    profiles = {row.get('uID'): row for row in root.iter()
                if _tag(row) == 'fuselageProfile' and row.get('uID')}
    for fuselage_index, fuselage in enumerate(fuselages, 1):
        fuselage_name = _text(_child(fuselage, 'name'), fuselage.get('uID') or f'Fuselage {fuselage_index}')
        prefix = f'f{fuselage_index}'
        sections = _children(_child(fuselage, 'sections'), 'section')
        if not sections:
            warnings.append(f'{fuselage_name}: no sections; skipped')
            continue
        try:
            parent_uid = _text(_child(fuselage, 'parentUID'))
            if parent_uid:
                parent = next((row for row in model.iter() if row.get('uID') == parent_uid), None)
                if parent is None:
                    raise ValueError(f'parent {parent_uid} was not found')
                parent_translation, parent_scale, _ = _transform(parent)
                if parent_translation != (0, 0, 0) or parent_scale != (1, 1, 1):
                    raise ValueError('nonidentity parent transformations are not supported by the wireframe importer')
            fuselage_translation, fuselage_scale, _ = _transform(fuselage)
            offsets = [parameter('Length', prefix + 'Offset' + axis.upper(), value)
                       for axis, value in zip('xyz', fuselage_translation)]
            element_to_section = {}
            for section_index, section in enumerate(sections, 1):
                elements = _children(_child(section, 'elements'), 'element')
                element = next(iter(elements), None)
                if element is None or not element.get('uID'):
                    raise ValueError('a fuselage section has no profile element UID')
                if len(elements) > 1:
                    warnings.append(f'{fuselage_name}: additional elements in section {section_index} were omitted')
                profile_uid = _text(_child(element, 'profileUID'))
                if profile_uid not in profiles:
                    raise ValueError(f'fuselage profile {profile_uid or "(missing)"} was not found')
                landmarks = _profile_coordinates(profiles[profile_uid])
                section_translation, section_scale, _ = _transform(section)
                element_translation, element_scale, _ = _transform(element, allow_zero_scale=True)
                center = [section_translation[i] + section_scale[i] * element_translation[i]
                          for i in range(3)]
                center_refs = [parameter('Length', f'{prefix}Section{section_index}{axis.upper()}', value)
                               for axis, value in zip('xyz', center)]
                width = parameter('Length', f'{prefix}Width{section_index}',
                                  section_scale[1] * element_scale[1] * fuselage_scale[1])
                height = parameter('Length', f'{prefix}Height{section_index}',
                                   section_scale[2] * element_scale[2] * fuselage_scale[2])
                depth = parameter('Length', f'{prefix}Depth{section_index}',
                                  section_scale[0] * element_scale[0] * fuselage_scale[0])
                center_name = f'{prefix}Center{section_index}'
                point(center_name, 'PointXYZ', {
                    axis: f'{offsets[i]} + {_format(fuselage_scale[i])} * {center_refs[i]}'
                    for i, axis in enumerate('xyz')}, f'{fuselage_name} section {section_index} center')
                for side, coordinates in landmarks.items():
                    point(f'{prefix}{side.title()}{section_index}', 'PointOffset', {
                        'referencePoint': f'geometry.{center_name}',
                        'dx': f'{_format(coordinates[0])} * {depth}',
                        'dy': f'{_format(coordinates[1])} * {width}',
                        'dz': f'{_format(coordinates[2])} * {height}',
                    }, f'{fuselage_name} section {section_index} {side}')
                if element_scale[1] and element_scale[2]:
                    for a, b in (('Top', 'Right'), ('Right', 'Bottom'), ('Bottom', 'Left'), ('Left', 'Top')):
                        line(f'{prefix}Section{section_index}{a}{b}',
                             f'{prefix}{a}{section_index}', f'{prefix}{b}{section_index}')
                element_to_section[element.get('uID')] = section_index
            segments = _children(_child(fuselage, 'segments'), 'segment')
            pairs = []
            for segment in segments:
                start = element_to_section.get(_text(_child(segment, 'fromElementUID')))
                end = element_to_section.get(_text(_child(segment, 'toElementUID')))
                if start and end:
                    pairs.append((start, end))
                else:
                    warnings.append(f'{fuselage_name}: a segment references an omitted element; skipped')
            if not segments:
                pairs = [(index, index + 1) for index in range(1, len(sections))]
            for segment_index, (start, end) in enumerate(pairs, 1):
                for side in ('Center', 'Top', 'Bottom', 'Right', 'Left'):
                    line(f'{prefix}{side}Rail{segment_index}',
                         f'{prefix}{side}{start}', f'{prefix}{side}{end}')
            if fuselage.get('symmetry'):
                warnings.append(f'{fuselage_name}: symmetry is not mirrored in the authored-side wireframe')
            counts['fuselages'] += 1
        except ValueError as exc:
            raise ValueError(f'{fuselage_name}: {exc}') from exc

    for wing_index, wing in enumerate(wings, 1):
        wing_name = _text(_child(wing, 'name'), wing.get('uID') or f'Wing {wing_index}')
        prefix = f'w{wing_index}'
        sections = _children(_child(wing, 'sections'), 'section')
        if not sections:
            warnings.append(f'{wing_name}: no sections; skipped')
            continue
        try:
            parent_uid = _text(_child(wing, 'parentUID'))
            if parent_uid:
                parent = next((row for row in model.iter() if row.get('uID') == parent_uid), None)
                if parent is None:
                    raise ValueError(f'parent {parent_uid} was not found')
                parent_translation, parent_scale, _ = _transform(parent)
                if parent_translation != (0, 0, 0) or parent_scale != (1, 1, 1):
                    raise ValueError('nonidentity parent transformations are not supported by the wireframe importer')
            wing_translation, wing_scale, wing_rotation = _transform(wing, allow_rotation=True)
            offsets = [parameter('Length', prefix + 'Offset' + axis.upper(), value)
                       for axis, value in zip('xyz', wing_translation)]
            wing_angles = rotation_parameters(prefix + 'Rotation', wing_rotation)
            section_rows = []
            element_to_section = {}
            for section_index, section in enumerate(sections, 1):
                section_uid = section.get('uID')
                elements = _children(_child(section, 'elements'), 'element')
                element = next(iter(elements), None)
                if not section_uid or element is None or not element.get('uID'):
                    raise ValueError('a section has no UID or airfoil element')
                if len(elements) > 1:
                    warnings.append(f'{wing_name}: additional elements in section {section_uid} were omitted')
                airfoil_uid = _text(_child(element, 'airfoilUID'))
                if airfoil_uid not in airfoils:
                    raise ValueError(f'airfoil {airfoil_uid or "(missing)"} has no usable pointList/x')
                section_translation, section_scale, section_rotation = _transform(section, allow_rotation=True)
                element_translation, element_scale, element_rotation = _transform(element, allow_rotation=True)
                xmin, xmax = airfoils[airfoil_uid]
                if xmax <= xmin:
                    raise ValueError('an airfoil has zero chord')
                section_offsets = tuple(parameter('Length', f'{prefix}Section{section_index}{axis.upper()}', value)
                                        for axis, value in zip('xyz', section_translation))
                element_offsets = tuple(parameter('Length', f'{prefix}Element{section_index}{axis.upper()}', value)
                                        for axis, value in zip('xyz', element_translation))
                section_angles = rotation_parameters(f'{prefix}Section{section_index}Rotation', section_rotation)
                element_angles = rotation_parameters(f'{prefix}Element{section_index}Rotation', element_rotation)
                chord = parameter('Length', f'{prefix}Chord{section_index}', (xmax - xmin) * element_scale[0])
                section_rows.append((section_uid, element.get('uID'), section_offsets, element_offsets,
                                     section_scale, section_angles, element_angles, chord, xmin / (xmax - xmin)))
                element_to_section[element.get('uID')] = section_index
            positionings = {_text(_child(row, 'toSectionUID')): row
                            for row in _children(_child(wing, 'positionings'), 'positioning')
                            if _text(_child(row, 'toSectionUID'))}
            section_index_by_uid = {row[0]: index for index, row in enumerate(section_rows, 1)}
            positions: list[tuple[str, ...]] = []
            for index, (uid, _, section_offsets, element_offsets, section_scale,
                        section_angles, element_angles, chord, xmin_fraction) in enumerate(section_rows, 1):
                lead, trail = f'{prefix}Leading{index}', f'{prefix}Trailing{index}'
                positioning = positionings.get(uid)
                from_index = None
                if positioning is not None:
                    from_uid = _text(_child(positioning, 'fromSectionUID'))
                    if from_uid:
                        from_index = section_index_by_uid.get(from_uid)
                        if from_index is None or from_index >= index:
                            raise ValueError('positioning fromSectionUID must reference an earlier section')
                    length, sweep, dihedral = _positioning(positioning)
                    distance = parameter('Length', f'{prefix}Distance{index}', length)
                    sweep_ref = parameter('Angle', f'{prefix}Sweep{index}', sweep)
                    dihedral_ref = parameter('Angle', f'{prefix}Dihedral{index}', dihedral)
                    step = [f'{distance} * sin({sweep_ref})',
                            f'{distance} * cos({sweep_ref}) * cos({dihedral_ref})',
                            f'{distance} * cos({sweep_ref}) * sin({dihedral_ref})']
                else:
                    step = ['0 m'] * 3
                    if index > 1:
                        warnings.append(f'{wing_name}: section {uid} has no positioning; using section translation only')
                position = tuple(step) if from_index is None else _sum_vectors(positions[from_index - 1], tuple(step))
                positions.append(position)
                airfoil_start = (f'{_format(xmin_fraction)} * {chord}', '0 m', '0 m')
                element_point = _sum_vectors(element_offsets, _rotate_vector(airfoil_start, element_angles))
                section_point = _sum_vectors(section_offsets,
                    _rotate_vector(_scale_vector(element_point, section_scale), section_angles))
                wing_point = _sum_vectors(tuple(offsets),
                    _rotate_vector(_scale_vector(_sum_vectors(position, section_point), wing_scale), wing_angles))
                point(lead, 'PointXYZ', dict(zip('xyz', wing_point)), f'{wing_name} section {index} leading')
                chord_vector = _rotate_vector(_scale_vector(
                    _rotate_vector(_scale_vector(_rotate_vector((chord, '0 m', '0 m'), element_angles), section_scale),
                                   section_angles), wing_scale), wing_angles)
                point(trail, 'PointOffset', dict(referencePoint=f'geometry.{lead}',
                                                **dict(zip(('dx', 'dy', 'dz'), chord_vector))),
                      f'{wing_name} section {index} trailing')
                line(f'{prefix}Chord{index}Line', lead, trail)
            segments = _children(_child(wing, 'segments'), 'segment')
            pairs = []
            for segment in segments:
                start = element_to_section.get(_text(_child(segment, 'fromElementUID')))
                end = element_to_section.get(_text(_child(segment, 'toElementUID')))
                if start and end:
                    pairs.append((start, end))
                else:
                    warnings.append(f'{wing_name}: a segment references an omitted element; skipped')
            if not segments:
                pairs = [(index, index + 1) for index in range(1, len(section_rows))]
            for segment_index, (start, end) in enumerate(pairs, 1):
                line(f'{prefix}LeadingEdge{segment_index}', f'{prefix}Leading{start}', f'{prefix}Leading{end}')
                line(f'{prefix}TrailingEdge{segment_index}', f'{prefix}Trailing{start}', f'{prefix}Trailing{end}')
            if wing.get('symmetry'):
                warnings.append(f'{wing_name}: symmetry is not mirrored in the authored-side wireframe')
            counts['wings'] += 1
        except ValueError as exc:
            raise ValueError(f'{wing_name}: {exc}') from exc
    if not counts['points']:
        raise ValueError('No supported CPACS wing or fuselage sections could be imported')
    warnings.append('Only aircraft wing and fuselage point/line skeletons were imported; other CPACS geometry was omitted')
    summary = (f'CPACS aircraft skeleton: {counts["wings"]} wing(s), '
               f'{counts["fuselages"]} fuselage(s), points and lines only.')
    source = '\n'.join([
        f'MT {class_name} {{',
        f'  descriptor {{ version "0.4"; usage Instance; source "CPACS"; sourceFile {json.dumps(source_name)}; }}',
        f'  naturalLanguage {{ summary {json.dumps(summary)}; }}',
        '  configuration {', *parameters, '  }',
        '  geometry {',
        '    frame CoordinateFrame world { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }',
        *geometry, '  }', '}', '',
    ])
    return {'source': source, 'counts': counts, 'warnings': warnings}
