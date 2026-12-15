"""A warning for a main size nobody gave (MT review Q7, 2026-12-13).

`module Geometry.Solids.Box b;` with sizeX and sizeY and no sizeZ built a block 1 m high without a word: the class default stands in for
the size that was forgotten. Making the sizes required would stop old files, so the build goes on and names the size it filled in.

Only the sizes a shape cannot do without are listed, not every default: a fillet's radius, a wall or a tolerance left at its default is a
choice. The Studio writes the sizes of a feature inserted from the ribbon into the file (moduleCommands.js defaultBindings), so a size
accepted in a panel is a given one. The check reads the open file only: a part's own file says its own forgotten sizes."""
from __future__ import annotations

from mtstudio.language.mt_descriptor import parse_descriptor

# class -> its main sizes. 'radius|diameter': either one gives the size. A dictionary says when the size counts: the choice input and the
# values of it that use the size.
_BLIND = {'end': ('blind', 'mid plane')}
_IN_XY = {'plane': ('XY',)}
MAIN_SIZES = {
    'Geometry.Solids.Box': ('sizeX', 'sizeY', 'sizeZ'),
    'Geometry.Solids.Wedge': ('sizeX', 'sizeY', 'sizeZ'),
    'Geometry.Solids.Cylinder': ('radius|diameter',),
    'Geometry.Solids.CylinderAt': ('height', 'radius|diameter'),
    'Geometry.Solids.CylindersAlongLines': ('radius',),
    'Geometry.Solids.Cone': ('radiusStart|diameterStart', 'radiusEnd|diameterEnd'),
    'Geometry.Solids.Sphere': ('radius|diameter',),
    'Geometry.Solids.SpheresAtPoints': ('radius',),
    'Geometry.Solids.Torus': ('majorRadius', 'minorRadius'),
    'Geometry.Solids.Coil': ('radius|diameter', 'wire'),
    'Geometry.Solids.PipeAlongCurve': ('radius|diameter',),
    'Geometry.Solids.ShapedTube': ('width',),
    'Geometry.Solids.HollowTube': ('x2|y2|z2', 'radius', 'wall'),
    'Geometry.Solids.RectBeam': ('width', 'height', 'wall'),
    'Geometry.Solids.PlanarQuadPlate': ('thickness',),
    'Geometry.Solids.Extrude': (('distance', _BLIND),),
    'Geometry.Solids.ExtrudeClosedProfile': ('distance',),
    'Geometry.Solids.ExtrudedProfile': ('distance',),
    'Geometry.Solids.ExtrudeSymmetric': ('distance',),
    'Geometry.Solids.ExtrudeDrafted': ('distance',),
    'Geometry.Solids.ExtrudeThin': ('distance', 'wall'),
    'Geometry.Solids.ExtrudeTwoSides': ('distance', 'distance2'),
    'Geometry.Operations.ExtrudeCut': ('distance',),
    'Geometry.Operations.FeatureExtrude': (('distance', {'extent': ('distance',)}),),
    'Geometry.Operations.HoleSolid': ('diameter', 'depth'),
    'Geometry.Profiles.CircleProfile': ('radius',),
    'Geometry.Profiles.CircularSection': ('radius',),
    'Geometry.Profiles.RectangleProfile': ('width', 'height'),
    'Geometry.Profiles.RectangleProfile2': (('lx', _IN_XY), ('ly', _IN_XY)),
    'Geometry.Profiles.RoundedRectangleProfile': ('width', 'height', 'cornerRadius'),
    'Geometry.Profiles.AnnularSectorProfile': ('innerRadius', 'outerRadius'),
    'Geometry.Profiles.NacaFourDigitProfile': ('chord',),
}


def _modules(rows):
    for row in rows or []:
        if row.get('kind') == 'module':
            yield row
        for key in ('body', 'then', 'else'):
            yield from _modules(row.get(key))


def _counts(when, bindings, parameters) -> bool:
    """Whether the size is used at all: `end = "through all"` needs no distance. A choice worked out by an expression is not guessed at."""
    for name, values in when.items():
        choice = bindings.get(name) or parameters[name]['expression']
        if not (choice.get('kind') == 'string' and choice.get('value') in values):
            return False
    return True


def _millimetres(parameter) -> str:
    from mtstudio.language.mt_compute import ComputeRuntime
    metres = ComputeRuntime({'methods': [], 'source_root': '.'}).expression(parameter['expression'], {}).value
    return f'{metres * 1000:g} mm'


def _listed(words) -> str:
    return words[0] if len(words) == 1 else ', '.join(words[:-1]) + ' and ' + words[-1]


def forgotten_sizes(source: str, catalog: dict) -> list[str]:
    """`b: sizeZ is not given, so this Box gets 1000 mm ...`, one row per module of the file that leaves a main size out."""
    short = {name.rsplit('.', 1)[-1] for name in MAIN_SIZES}
    if not any(name in source for name in short):
        return []
    try:
        rows = list(_modules(parse_descriptor(source).get('body')))
    except (ValueError, IndexError):      # the build says what is wrong with the file (a file cut off in the middle is an IndexError)
        return []
    wanted = {row['class'] for row in rows} & set(MAIN_SIZES)
    if not wanted:
        return []
    classes = {method['qualified_class']: {p['name']: p for p in method['parameters']} for method in catalog['methods'] if method.get('qualified_class') in wanted}
    found = []
    for row in rows:
        parameters, bindings, missing = classes.get(row['class']), row.get('bindings') or {}, []
        if parameters is None:
            continue
        for size in MAIN_SIZES[row['class']]:
            size, when = size if isinstance(size, tuple) else (size, {})
            names = size.split('|')
            if not any(name in bindings for name in names) and _counts(when, bindings, parameters):
                missing.append((names[0], _millimetres(parameters[names[0]])))
        if missing:
            names, sizes = [name for name, _ in missing], [value for _, value in missing]
            text = (f"{row['id']}: {_listed(names)} {'is' if len(names) == 1 else 'are'} not given, so this {row['class'].rsplit('.', 1)[-1]} gets {_listed(sizes)}. "
                    f"Write {row['id']}.{names[0]} = ...; with the size you want")
            if text not in found:
                found.append(text)
    return found
