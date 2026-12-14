"""What a person (or the Chat's part planner) needs to design a STEP part again from scratch: its size, volume, holes, round bosses,
countersinks, bends and flat levels, in words and millimetres. This is the Chat's Rebuild, beside Convert (tools/step_to_mt_batch.py),
which traces the faces: Rebuild only measures, and the part is then made with features of its own.

Coordinates are from the part's lowest corner. Nothing is changed.
"""
from __future__ import annotations

import math
from pathlib import Path

LIMIT = 6000          # characters: the Chat takes a message of 8000
ROWS = 14             # rows of a kind listed; the rest are counted


def _number(value):
    text = f'{value:.2f}'.rstrip('0').rstrip('.')
    return '0' if text == '-0' else text


def _axis_name(direction):
    for index, name in enumerate('XYZ'):
        if abs(abs(direction[index]) - 1) < 1e-4:
            return name
    return '(' + ', '.join(_number(v) for v in direction) + ')'


def _outlines(shape, low, size) -> list:
    """The outline of the biggest flat end face on each axis (at its lowest level), as corner points in the other two axes, when it is
    not just the whole box. A round edge is marked with its radius. This is what tells an L from a block."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    merge = ShapeUpgrade_UnifySameDomain(shape, True, True, True)   # a part fused from blocks has its flat ends in pieces
    merge.Build()
    shape = merge.Shape()
    best = {}
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        explorer.Next()
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        normal = surface.Plane().Axis().Direction()
        vector = (normal.X(), normal.Y(), normal.Z())
        i = next((k for k in range(3) if abs(abs(vector[k]) - 1) < 1e-9), None)
        if i is None:
            continue
        at = surface.Plane().Location()
        if abs((at.X(), at.Y(), at.Z())[i] - low[i]) > 1e-6:
            continue
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        if props.Mass() > best.get(i, (0,))[0]:
            best[i] = (props.Mass(), face)
    rows = []
    for i, (_, face) in sorted(best.items()):
        a, b = [k for k in range(3) if k != i]
        points, arcs = [], 0
        walker = BRepTools_WireExplorer(BRepTools.OuterWire_s(face))
        while walker.More():
            edge = walker.Current()
            walker.Next()
            curve = BRepAdaptor_Curve(edge)
            ends = [curve.FirstParameter(), curve.LastParameter()]
            if edge.Orientation() == TopAbs_REVERSED:
                ends.reverse()
            start = curve.Value(ends[0])
            xyz = (start.X(), start.Y(), start.Z())
            mark = ''
            if curve.GetType() == GeomAbs_Circle:
                mid = curve.Value((ends[0] + ends[1]) / 2)
                arcs += 1
                mark = f' (round edge, radius {_number(curve.Circle().Radius())}, passing ({_number((mid.X(), mid.Y(), mid.Z())[a] - low[a])}, {_number((mid.X(), mid.Y(), mid.Z())[b] - low[b])}))'
            points.append(f'({_number(xyz[a] - low[a])}, {_number(xyz[b] - low[b])}){mark}')
        if len(points) <= 4 and not arcs and len(points) == 4:
            continue    # a plain rectangle says nothing the size does not
        rows.append(f'Outline seen along {"XYZ"[i]} (the face at {"XYZ"[i]} = 0), in ({"XYZ"[a]}, {"XYZ"[b]}), going round: ' + ' to '.join(points) + ' and back.')
    return rows


def measure(path) -> dict:
    """The raw numbers of one STEP file."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.Bnd import Bnd_Box
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Torus
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import bbox_limits, occ_face, volume_properties

    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise ValueError('The STEP file could not be read')
    reader.TransferRoots()
    shape = reader.OneShape()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    x0, y0, z0, x1, y1, z1 = bbox_limits(box)
    low = (x0, y0, z0)
    properties = GProp_GProps()
    volume_properties(shape, properties)

    solids = 0
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        solids += 1
        explorer.Next()

    rounds, cones, tori, levels, other, count = {}, {}, {}, {}, 0, 0
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        explorer.Next()
        count += 1
        surface = BRepAdaptor_Surface(face)
        kind, inward = surface.GetType(), face.Orientation() == TopAbs_REVERSED   # reversed: the material is outside the round surface
        if kind in (GeomAbs_Cylinder, GeomAbs_Cone):
            solid = surface.Cylinder() if kind == GeomAbs_Cylinder else surface.Cone()
            axis = solid.Axis()
            d = [axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()]
            if next((v for v in d if abs(v) > 1e-9), 1) < 0:
                d = [-v for v in d]
            p = [axis.Location().X() - low[0], axis.Location().Y() - low[1], axis.Location().Z() - low[2]]
            along = sum(a * b for a, b in zip(p, d))
            foot = tuple(_number(a - along * b) for a, b in zip(p, d))      # the axis' point nearest the corner: one per axis line
            # how far the face runs along its axis
            ends = sorted(along + (surface.Value(surface.FirstUParameter(), v).XYZ().Dot(axis.Direction().XYZ())
                                   - axis.Location().XYZ().Dot(axis.Direction().XYZ())) * (1 if d[0] * axis.Direction().X() + d[1] * axis.Direction().Y() + d[2] * axis.Direction().Z() > 0 else -1)
                          for v in (surface.FirstVParameter(), surface.LastVParameter()))
            if kind == GeomAbs_Cylinder:
                key = ('hole' if inward else 'round', _number(2 * solid.Radius()), _axis_name(d))
                span = rounds.setdefault(key, {}).setdefault(foot, list(ends) + [0.0])
                span[0], span[1] = min(span[0], ends[0]), max(span[1], ends[1])
                span[2] += math.degrees(surface.LastUParameter() - surface.FirstUParameter())   # a hole or boss is the whole circle, a fillet a part
            else:
                key = ('countersink or chamfer' if inward else 'chamfer or taper', _number(2 * abs(math.degrees(solid.SemiAngle()))), _axis_name(d))
                cones.setdefault(key, set()).add(foot)
        elif kind == GeomAbs_Torus:
            torus = surface.Torus()
            key = (_number(torus.MajorRadius()), _number(torus.MinorRadius()))
            tori[key] = tori.get(key, 0) + 1
        elif kind == GeomAbs_Plane:
            normal = surface.Plane().Axis().Direction()
            name = _axis_name([normal.X(), normal.Y(), normal.Z()])
            if name in 'XYZ':
                i = 'XYZ'.index(name)
                at = surface.Plane().Location()
                levels.setdefault(name, set()).add(round((at.X(), at.Y(), at.Z())[i] - low[i], 2))
        else:
            other += 1
    return {'size': [x1 - x0, y1 - y0, z1 - z0], 'volume': abs(properties.Mass()), 'solids': solids, 'faces': count,
            'rounds': rounds, 'cones': cones, 'tori': tori, 'levels': levels, 'free_faces': other,
            'outlines': _outlines(shape, low, (x1 - x0, y1 - y0, z1 - z0))}


def words(facts: dict) -> str:
    x, y, z = facts['size']
    lines = [f'Size: {_number(x)} (X) x {_number(y)} (Y) x {_number(z)} (Z) mm. Volume: {facts["volume"]:.0f} mm3. '
             f'{facts["solids"]} solid{"s" if facts["solids"] != 1 else ""}, {facts["faces"]} faces. Positions are from the lowest corner.']
    rows = sorted(facts['rounds'].items(), key=lambda row: -float(row[0][1]))
    for (kind, diameter, axis), feet in rows[:ROWS]:
        places = '; '.join(f'at ({", ".join(foot)}) from {_number(span[0])} to {_number(span[1])}' for foot, span in list(feet.items())[:6])
        if all(span[2] < 340 for span in feet.values()):   # only part of a circle: a fillet or rounded corner, not a hole or boss
            what = f'Rounded edge, radius {_number(float(diameter) / 2)} (an inside fillet or a rounded corner, not a hole)' if kind == 'hole' else                 f'Rounded edge, radius {_number(float(diameter) / 2)} (an outside fillet or rounded corner, not a boss)'
            lines.append(f'{what}: axis {axis}, {len(feet)} place{"s" if len(feet) != 1 else ""}: {places}' + (' ...' if len(feet) > 6 else ''))
            continue
        what = 'Hole' if kind == 'hole' else 'Boss or shaft'
        lines.append(f'{what}: diameter {diameter}, axis {axis}, {len(feet)} axis position{"s" if len(feet) != 1 else ""}: {places}'
                     + (' ...' if len(feet) > 6 else ''))
    if len(rows) > ROWS:
        lines.append(f'{len(rows) - ROWS} more round sizes, smaller than these.')
    for (kind, angle, axis), feet in list(facts['cones'].items())[:ROWS]:
        lines.append(f'{kind.capitalize()}: {angle} degrees included, axis {axis}, at ' + '; '.join(f'({", ".join(foot)})' for foot in sorted(feet)[:6]))
    for (major, minor), n in list(facts['tori'].items())[:ROWS]:
        lines.append(f'Bend or fillet ring: centre line radius {major}, tube radius {minor} ({n} faces)')
    for name, values in sorted(facts['levels'].items()):
        ordered = sorted(values)
        lines.append(f'Flat faces square to {name} at {name} = ' + ', '.join(_number(v) for v in ordered[:ROWS]) + (' ...' if len(ordered) > ROWS else ''))
    lines.extend(facts.get('outlines', [])[:3])
    if facts['free_faces']:
        lines.append(f'{facts["free_faces"]} free-form faces that these numbers do not describe.')
    return '\n'.join(lines)[:LIMIT]


def rebuild_request(library, source_path) -> dict:
    """The message the Chat puts in its box for Rebuild: `source_path` is the part's class file in an imported project's stepparts/."""
    import re
    library = Path(library).resolve()
    path = (library / source_path).resolve()
    parts = Path(source_path).parts
    if not path.is_file() or len(parts) != 4 or parts[0] != 'User Library' or parts[2] != 'stepparts' or not path.is_relative_to(library):
        raise ValueError('Rebuild works on a part in a project\'s stepparts folder')
    match = re.search(r'body\.path = "User Library/[^/]+/reference/([^"/]+)\.step"', path.read_text(encoding='utf-8-sig'))
    step = library / 'User Library' / parts[1] / 'reference' / f'{match.group(1)}.step' if match else None
    if step is None or not step.is_file():
        raise ValueError('The STEP file of this part is not in the project')
    facts = measure(step)
    head = ('Make this part again as a clean parametric model, with named parameters and features (extrude, revolve, hole, fillet, pattern), '
            'not by tracing faces. These numbers were measured from its STEP file, in mm. Ask me about anything they do not settle.\n')
    return {'message': head + words(facts), 'volume_mm3': facts['volume'], 'solids': facts['solids'], 'faces': facts['faces']}
