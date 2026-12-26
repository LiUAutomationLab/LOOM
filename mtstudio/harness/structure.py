"""From a built weldment model to a frame the beam solver can load: members, joints, sections, materials.

Each member of a weldment (a solid with a `Stock` property such as "SHS 40 x 40 x 3") becomes a beam along its centre line:

  * the **axis** is the solid's principal direction, through its volume centroid;
  * the **ends** are where that axis meets the planes of the member's cut ends, so a mitred or butted end gives the true centre-line
    end, not the long point of the cut;
  * the **section** is rebuilt from the stock name through the same outline the weldment was cut from, so its area and inertias
    are those of the real profile;
  * the **material** is the one assigned to the member, from the library's table (modulus, yield, density).

A member whose end stops at the face of another (a butt or a tee) is joined to that member's centre line, which is how a frame is
idealised for analysis; the joint is treated as rigid. Plates (gussets, base plates), welds, fasteners and anything without a stock
name are left out and counted in the notes, because a number that silently ignored them would flatter the frame.

What this cannot know from a solid, and says so: a member turned about its own axis (the section is taken unrotated), and sections
whose centroid is off the line (angles, channels and tees are treated as centred).
"""
from __future__ import annotations

import math
import math
import re

import numpy as np

from mtstudio.physics import beam

SHAPES = {'SHS': r'SHS (?P<a>[\d.]+) x (?P<b>[\d.]+) x (?P<t>[\d.]+)', 'RHS': r'RHS (?P<h>[\d.]+) x (?P<w>[\d.]+) x (?P<t>[\d.]+)', 'CHS': r'CHS (?P<w>[\d.]+) x (?P<t>[\d.]+)',
          'angle': r'L (?P<w>[\d.]+) x (?P<h>[\d.]+) x (?P<t>[\d.]+)', 'channel': r'C (?P<h>[\d.]+) x (?P<w>[\d.]+) x (?P<t>[\d.]+)/(?P<f>[\d.]+)',
          'I': r'I (?P<h>[\d.]+) x (?P<w>[\d.]+) x (?P<t>[\d.]+)/(?P<f>[\d.]+)', 'T': r'T (?P<w>[\d.]+) x (?P<h>[\d.]+) x (?P<t>[\d.]+)/(?P<f>[\d.]+)',
          'flat': r'FL (?P<w>[\d.]+) x (?P<h>[\d.]+)', 'tube': r'Tube (?P<w>[\d.]+)(?: x (?P<t>[\d.]+))?'}
CENTROID_OFF_LINE = {'angle', 'channel', 'T'}
UNROTATED_ASSUMED = {'RHS', 'angle', 'channel', 'I', 'T', 'flat'}


def parse_stock(stock: str):
    """(profile, width, height, wall, flange) in metres from a stock name, or None when it is not a standard profile."""
    text = ' '.join(str(stock or '').split())
    try:   # the size catalog's own names (SHS 50x50x3, UPN 100, IPE 200) are what a model's `size` input writes into Stock
        from mtstudio.kernel.geometry_frame import library_profile
        return library_profile(text)[1]
    except ValueError:
        pass
    for profile, pattern in SHAPES.items():
        found = re.fullmatch(pattern, text)
        if not found:
            continue
        g = {key: float(value) / 1000.0 for key, value in found.groupdict().items() if value is not None}   # an optional part that is absent (the wall of a solid bar) is left out
        if profile == 'SHS':
            return profile, g['a'], g['b'], g['t'], 0.0
        if profile == 'RHS':
            return profile, g['w'], g['h'], g['t'], 0.0
        if profile == 'CHS':
            return profile, g['w'], g['w'], g['t'], 0.0
        if profile == 'tube':   # a bent tube is named Tube 20 x 3 (outside diameter, wall) or Tube 22 for a bar: a round section either way
            return 'CHS', g['w'], g['w'], g.get('t', 0.0), 0.0
        if profile == 'flat':
            return profile, g['w'], g['h'], 0.0, 0.0
        return profile, g['w'], g['h'], g['t'], g.get('f', 0.0)
    return None


def section_for(stock: str) -> beam.Section | None:
    from mtstudio.kernel.geometry_frame import section_outline
    parsed = parse_stock(stock)
    if not parsed:
        return None
    profile, width, height, wall, flange = parsed
    outline = section_outline(profile, width, height, wall, flange)
    torsion = None
    if profile in {'SHS', 'RHS'} and wall > 0:   # a closed tube, Bredt-Batho with the true wall
        torsion = 4.0 * ((width - wall) * (height - wall)) ** 2 * wall / (2.0 * ((width - wall) + (height - wall)))
    return beam.section_from_outline(stock, outline, torsion)


def material_for(name: str, root) -> beam.Material | None:
    from mtstudio.kernel import materials
    try:
        row = materials.get(name, root)
    except ValueError:
        return None
    if not row.get('youngs_gpa') or not row.get('density'):
        return None
    return beam.Material(name, row['youngs_gpa'] * 1e9, row.get('poisson') or 0.3, float(row['density']), (row['yield_mpa'] * 1e6) if row.get('yield_mpa') else None)


def _mesh_arrays(mesh: dict):
    vertices = np.asarray(mesh.get('vertices') or [], dtype=float)
    triangles = np.asarray(mesh.get('triangles') or [], dtype=int)
    if vertices.ndim != 2 or triangles.ndim != 2 or len(vertices) < 4 or len(triangles) < 4:
        return None
    return vertices, triangles


def _cut_length(mesh: dict):
    """The member's recorded cut length in metres (the extent along its axis, long point to long point), or None."""
    found = re.match(r'\s*([\d.]+)\s*mm', str((mesh.get('properties') or {}).get('Cut length') or ''))
    return float(found.group(1)) / 1000.0 if found else None


def centre_line(mesh: dict, area: float):
    """(start, end) of a prismatic member's centre line, or None. Principal axis through the volume centroid, ends at the cut planes."""
    arrays = _mesh_arrays(mesh)
    if arrays is None:
        return None
    vertices, triangles = arrays
    a, b, c = (vertices[triangles[:, index]] for index in range(3))
    signed = np.einsum('ij,ij->i', a, np.cross(b, c)) / 6.0
    volume = signed.sum()
    if abs(volume) < 1e-12:
        return None
    centroid = ((a + b + c) / 4.0 * signed[:, None]).sum(axis=0) / volume
    centred = vertices - vertices.mean(axis=0)
    candidates = np.linalg.svd(centred, full_matrices=False)[2]   # the principal directions; for a long member the first one is the axis
    cut = _cut_length(mesh)
    if cut is not None:   # a stubby member (shorter than it is wide) has no obvious axis: the one whose extent is the recorded cut length is
        axis = min(candidates, key=lambda row: abs(np.ptp(vertices @ row) - cut)).copy()
    else:
        axis = candidates[0].copy()
    axis /= np.linalg.norm(axis)
    normals = np.cross(b - a, c - a)
    areas = np.linalg.norm(normals, axis=1) / 2.0
    keep = areas > 1e-12
    unit = np.zeros_like(normals)
    unit[keep] = normals[keep] / (2.0 * areas[keep, None])
    middle = (a + b + c) / 3.0
    along = (middle - centroid) @ axis
    slope = np.abs(unit @ axis)
    ends = []
    for sign in (-1, 1):
        select = keep & (slope > 0.1) & (along * sign > 0) & (np.abs(along) > 0.25 * np.abs(vertices @ axis - centroid @ axis).max())
        if select.any():
            weight = areas[select]
            normal = (unit[select] * np.sign(unit[select] @ axis * sign)[:, None] * weight[:, None]).sum(axis=0)
            normal /= np.linalg.norm(normal)
            point = (middle[select] * weight[:, None]).sum(axis=0) / weight.sum()
            if abs(axis @ normal) > 0.1:   # a flat cut face (even a very oblique one, a mitre of a sharp corner): its centroid is exactly on the centre line (the volume centroid of a mitred member is not: it sits towards the outside of the corner)
                ends.append(point)
                continue
        extent = (vertices @ axis).max() if sign > 0 else (vertices @ axis).min()   # a coped or curved end: the extreme of the member
        ends.append(centroid + axis * (extent - centroid @ axis))
    start, end = ends
    if np.linalg.norm(end - start) < 1e-6:
        return None
    return start, end


# ---- member lines from the model's own build record ---------------------------------------------------------------------------------
# A solid keeps the recipe it was made from (mesh['build']): a straight member is a `member` with a start and an end, a bent tube a `bent_tube`
# with its polyline, and trims, caps, cuts and moves wrap them. Reading the recipe gives the exact centre line, bent tubes and members that
# were moved included, where recovering a line from the solid's shape can only guess at a bend.

def _rotation(axis: np.ndarray, angle: float) -> np.ndarray:
    axis = axis / np.linalg.norm(axis)
    x = np.array([[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]])
    return np.eye(3) + math.sin(angle) * x + (1.0 - math.cos(angle)) * (x @ x)


def _moved(lines: list, spec: dict):
    """The polylines after a transform node, or None for a kind that is not read here (mate, mirror)."""
    kind = spec.get('kind')
    if kind == 'translate':
        vector = np.asarray(spec['vector'], dtype=float)
        return [[point + vector for point in line] for line in lines]
    if kind == 'rotate':
        start = np.asarray(spec['axis_start'], dtype=float)
        matrix = _rotation(np.asarray(spec['axis_end'], dtype=float) - start, float(spec['angle']))
        return [[start + matrix @ (point - start) for point in line] for line in lines]
    if kind == 'place':
        matrix, vector = _rotation(np.array([0.0, 0.0, 1.0]), float(spec['angle'])), np.asarray(spec['vector'], dtype=float)
        return [[matrix @ point + vector for point in line] for line in lines]
    if kind == 'frame':
        rows = np.asarray(spec['matrix'], dtype=float)
        return [[rows[:, :3] @ point + rows[:, 3] for point in line] for line in lines]
    return None


def build_polylines(spec):
    """Centre-line polylines (lists of points, metres) read from a build record, or None when the recipe has a step that is not understood."""
    if not isinstance(spec, dict):
        return None
    op = spec.get('op')
    if op == 'member':
        start, end = np.asarray(spec['start'], dtype=float), np.asarray(spec['end'], dtype=float)
        length = float(np.linalg.norm(end - start))
        if length < 1e-9:
            return None
        direction = (end - start) / length
        return [[start - direction * float(spec.get('ext0') or 0.0), end + direction * float(spec.get('ext1') or 0.0)]]   # the solid is that long before it is trimmed
    if op == 'bent_tube':
        return [[np.asarray(point, dtype=float) for point in spec['points']]]
    if op == 'trim':   # the solid is cut at a plane: the centre line stops there too
        lines = build_polylines(spec.get('solid'))
        return None if lines is None else _clipped(lines, spec)
    if op == 'end_cap':
        return build_polylines(spec.get('solid'))
    if op == 'transform':
        base = build_polylines(spec.get('base'))
        return None if base is None else _moved(base, spec)
    if op == 'boolean':
        first = build_polylines(spec.get('a'))
        if spec.get('kind') == 'union':
            second = build_polylines(spec.get('b'))
            return None if first is None or second is None else first + second
        if spec.get('kind') == 'difference':
            return first   # what is cut away is not a member
        return None   # an intersection or anything else is not read here: the shape's own recovery decides
    return None


def _clipped(lines: list, spec: dict):
    """The polylines cut by a trim plane: only the part on the kept side stays, the cut end is moved to the plane."""
    try:
        origin, normal = np.asarray(spec['origin'], dtype=float), np.asarray(spec['normal'], dtype=float)
    except (KeyError, TypeError, ValueError):
        return lines   # a trim with no plane to read cuts nothing here
    sign = 1.0 if spec.get('keep', 'above') == 'above' else -1.0
    out = []
    for line in lines:
        distance = [sign * float((point - origin) @ normal) for point in line]
        kept = []
        for index, point in enumerate(line):
            if distance[index] >= -1e-9:
                kept.append(point)
            if index + 1 < len(line) and (distance[index] >= -1e-9) != (distance[index + 1] >= -1e-9):
                fraction = distance[index] / (distance[index] - distance[index + 1])
                kept.append(point + (line[index + 1] - point) * fraction)
        if len(kept) >= 2:
            out.append(kept)
    return out or None


def _has_union(spec) -> bool:
    if not isinstance(spec, dict):
        return False
    if spec.get('op') == 'boolean' and spec.get('kind') == 'union':
        return True
    return any(_has_union(spec.get(key)) for key in ('solid', 'base', 'a', 'b'))


def _segment_gap(a1, b1, a2, b2):
    """(distance, point on the first segment, point on the second) between two segments."""
    d1, d2, r = b1 - a1, b2 - a2, a1 - a2
    a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    s = t = 0.0
    if a > 1e-18 and e > 1e-18:
        b, c = d1 @ d2, d1 @ r
        denominator = a * e - b * b
        s = float(np.clip((b * f - c * e) / denominator, 0.0, 1.0)) if denominator > 1e-18 else 0.0
        t = (b * s + f) / e
        if t < 0.0:
            t, s = 0.0, float(np.clip(-c / a, 0.0, 1.0))
        elif t > 1.0:
            t, s = 1.0, float(np.clip((b - c) / a, 0.0, 1.0))
    p, q = a1 + d1 * s, a2 + d2 * t
    return float(np.linalg.norm(p - q)), p, q


def _is_connector(mesh: dict):
    """'bead' for a weld bead, 'plate' for a gusset or base plate, else None: what carries load from one member into another without being one."""
    build = mesh.get('build') or {}
    properties = mesh.get('properties') or {}
    if build.get('op') in {'weld', 'contact_weld'} or 'Weld size' in properties:
        return 'bead'
    if str(properties.get('Stock') or '').startswith('PL') or build.get('op') == 'gusset':
        return 'plate'
    return None


PIN_WORDS = re.compile(r'(?<![a-z])(screw|bolt|pin|rivet|axle)(?![a-z])')   # as words: not spindle, shipping, pinion or a Pinned sub-assembly


def _pin_of(mesh: dict):
    """A fastener or pin as {points, axis}: a solid named like one that is long compared with its width, with its axis from its shape."""
    name = (str(mesh.get('instance_path') or '') + ' ' + str(mesh.get('label') or '')).lower()
    if not PIN_WORDS.search(name):
        return None
    points = _sample(mesh)
    if len(points) < 4:
        return None
    centred = points - points.mean(axis=0)
    _, values, vectors = np.linalg.svd(centred, full_matrices=False)
    if values[0] < 1.5 * max(values[1], 1e-12):   # not elongated: a nut or a washer, which clamps and does not pin
        return None
    return {'points': points, 'axis': vectors[0], 'centre': points.mean(axis=0)}


def _is_body(mesh: dict) -> bool:
    """A solid that is part of the rigid structure when joints are \"bodies\": not a cable, a harness segment or a tyre."""
    properties = mesh.get('properties') or {}
    words = ' '.join(str(properties.get(key) or '') for key in ('Description', 'Wire', 'Wires', 'Run')).lower() + ' ' + str(mesh.get('material') or '').lower()
    return not any(word in words for word in ('cable', 'harness', 'rubber', 'wire'))


def _sample(mesh: dict, limit: int = 400, spacing: float = 0.01):
    """Points on a solid's surface, about `spacing` apart (a flat face has vertices only at its corners, so a bead in the middle of it, or a plate lying along
    a tube, would otherwise be missed). Thinned at random, with a fixed seed, to `limit`."""
    vertices = np.asarray(mesh.get('vertices') or [], dtype=float)
    if vertices.ndim != 2 or not len(vertices):
        return np.zeros((0, 3))
    triangles = np.asarray(mesh.get('triangles') or [], dtype=int)
    points = [vertices]
    if triangles.ndim == 2 and triangles.shape[1] == 3 and len(triangles) and triangles.max() < len(vertices):
        a, b, c = (vertices[triangles[:, index]] for index in range(3))
        longest = np.maximum(np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1)), np.linalg.norm(a - c, axis=1))
        divisions = np.clip(np.ceil(longest / spacing), 1, 12).astype(int)
        for k in np.unique(divisions):
            here = divisions == k
            for i in range(int(k) + 1):
                for j in range(int(k) + 1 - i):
                    u, v = i / k, j / k
                    points.append(a[here] * (1 - u - v) + b[here] * u + c[here] * v)
    points = np.vstack(points)
    if len(points) > limit:
        points = points[np.random.default_rng(1).permutation(len(points))[:limit]]
    return points


def _surface(mesh: dict, limit: int = 3000):
    """(a, b, c) corner arrays of a solid's triangles, thinned to `limit`, or None when the mesh has no triangles."""
    vertices = np.asarray(mesh.get('vertices') or [], dtype=float)
    triangles = np.asarray(mesh.get('triangles') or [], dtype=int)
    if vertices.ndim != 2 or triangles.ndim != 2 or triangles.shape[1] != 3 or not len(triangles) or triangles.max() >= len(vertices):
        return None
    triangles = triangles[:: max(1, len(triangles) // limit)]
    return vertices[triangles[:, 0]], vertices[triangles[:, 1]], vertices[triangles[:, 2]]


def _segment_distance(p, a, b):
    direction = b - a
    length2 = np.maximum((direction * direction).sum(axis=1), 1e-30)
    t = np.clip(((p - a) * direction).sum(axis=1) / length2, 0.0, 1.0)
    return np.linalg.norm(p - (a + t[:, None] * direction), axis=1)


def distance_to_surface(points: np.ndarray, surface) -> float:
    """The smallest distance from any of the points to the triangles, exact (in the face, or at an edge)."""
    a, b, c = surface
    ab, ac, bc, ca = b - a, c - a, c - b, a - c
    normal = np.cross(ab, ac)
    area2 = (normal * normal).sum(axis=1)
    flat = area2 < 1e-24
    best = np.inf
    for p in points:
        ap, bp, cp = p - a, p - b, p - c
        inside = ((np.cross(ab, ap) * normal).sum(axis=1) >= 0) & ((np.cross(bc, bp) * normal).sum(axis=1) >= 0) & ((np.cross(ca, cp) * normal).sum(axis=1) >= 0) & ~flat
        plane = np.abs((ap * normal).sum(axis=1)) / np.sqrt(np.maximum(area2, 1e-30))
        edges = np.minimum(np.minimum(_segment_distance(p, a, b), _segment_distance(p, b, c)), _segment_distance(p, c, a))
        best = min(best, float(np.where(inside, plane, edges).min()))
    return best


def _closest(point: np.ndarray, a: np.ndarray, b: np.ndarray):
    """(distance, parameter 0..1, closest point) from a point to a segment."""
    direction = b - a
    t = float(np.clip(((point - a) @ direction) / (direction @ direction), 0.0, 1.0))
    nearest = a + direction * t
    return float(np.linalg.norm(point - nearest)), t, nearest


class Assembly:
    """Members as centre lines with their sections and materials, joined where they meet, ready to become a solver frame."""

    def __init__(self):
        self.lines: list[dict] = []   # {a, b, section, material, name}
        self.ties: list[dict] = []    # {p, q, axis}: two points of two members held together by a bolt, a screw or a pin
        self.notes: list[str] = []

    @classmethod
    def from_meshes(cls, meshes: list[dict], root, default_material: str | None = None, joints: str = 'welds', fasteners: str = 'off') -> 'Assembly':
        assembly = cls()
        assembly.surfaces: dict = {}   # part position -> its triangles, for the real contact test
        assembly.clouds: dict = {}     # part position -> points on its surface
        pins = []
        skipped = {'plates': 0, 'other': 0}
        connectors, from_build, bent = [], 0, 0
        missing_material, unparsed = set(), set()
        for position, mesh in enumerate(meshes):
            stock = (mesh.get('properties') or {}).get('Stock')
            if fasteners != 'off' and stock is None:
                pin = _pin_of(mesh)
                if pin is not None:
                    pins.append(pin)
            kind = _is_connector(mesh) or ('body' if joints == 'bodies' and stock is None and _is_body(mesh) else None)
            if kind:   # a weld bead or a plate: not a member, but it can join two
                points = _sample(mesh)
                if len(points):
                    connectors.append({'points': points, 'low': points.min(axis=0), 'high': points.max(axis=0), 'kind': kind})
            if stock is None:
                skipped['other'] += 1
                continue
            if str(stock).startswith('PL'):
                skipped['plates'] += 1
                continue
            parsed = parse_stock(stock)
            section = section_for(stock) if parsed else None
            if not section:
                unparsed.add(str(stock))
                continue
            material = material_for(mesh.get('material') or default_material or '', root)
            if material is None:
                missing_material.add(mesh.get('material') or 'no material')
                continue
            name = mesh.get('label') or mesh.get('id') or str(stock)
            assembly.surfaces[position] = _surface(mesh)
            assembly.clouds[position] = _sample(mesh, 500)
            polylines = build_polylines(mesh.get('build'))
            if polylines and _has_union(mesh.get('build')):   # one solid made of several members: the stock on the mesh belongs to the first one only
                stocks = {str(row.get('Stock')) for row in (mesh.get('members') or []) if isinstance(row, dict) and row.get('Stock')}
                if len(stocks) > 1 or (len(polylines) > 1 and not mesh.get('members')):
                    unparsed.add(f'{name} (several members joined into one solid, of sections the model does not say)')
                    continue
            if polylines:   # the exact centre line, bends included, from how the member was made
                for polyline in polylines:
                    for index in range(len(polyline) - 1):
                        if np.linalg.norm(polyline[index + 1] - polyline[index]) > 1e-6:
                            assembly.lines.append({'a': polyline[index], 'b': polyline[index + 1], 'section': section, 'material': material, 'part': position, 'profile': parsed[0],
                                                   'name': name if len(polyline) == 2 else f'{name} / {index + 1}'})
                    bent += len(polyline) > 2
                from_build += 1
                continue
            line = centre_line(mesh, section.area)
            if line is None:
                unparsed.add(str(stock))
                continue
            assembly.lines.append({'a': line[0], 'b': line[1], 'section': section, 'material': material, 'name': name, 'profile': parsed[0], 'part': position})
        if missing_material:
            raise ValueError('These members have no material with a modulus and density in the table: ' + ', '.join(sorted(missing_material)) + '. Assign a material, or name a default one.')
        if skipped['plates']:
            assembly.notes.append(f'{skipped["plates"]} plate(s) (gussets, base plates) are not part of the model: they would add stiffness.')
        if skipped['other']:
            assembly.notes.append(f'{skipped["other"]} other solid(s) (welds, fasteners, bodies without a stock) are left out, including their weight.')
        if unparsed:
            assembly.notes.append('Not standard profiles, left out: ' + ', '.join(sorted(unparsed)) + '.')
        for profile in sorted({line['profile'] for line in assembly.lines} & UNROTATED_ASSUMED):
            assembly.notes.append(f'{profile} members are taken with their section unrotated about the axis.')
        if {line['profile'] for line in assembly.lines} & CENTROID_OFF_LINE:
            assembly.notes.append('Angles, channels and tees are treated as if the member line passed through their centroid.')
        if not assembly.lines:
            raise ValueError('The model has no weldment members to analyse: it needs members cut from standard profiles (Fabricate, Weldments).')
        if bent:
            assembly.notes.append(f'{bent} bent member(s) are taken as straight pieces between their bend points: the bend radius is ignored.')
        assembly.join()
        assembly.link(connectors, joints)
        assembly.pin(pins, fasteners)
        return assembly

    def join(self) -> None:
        """Snap each free end to the centre line of the member it stops against, and split that member there."""
        lines = self.lines
        for index, line in enumerate(lines):
            for end in ('a', 'b'):
                point = line[end]
                ends = [other[key] for other_index, other in enumerate(lines) if other_index != index for key in ('a', 'b')]
                if any(np.linalg.norm(point - other) < 1e-4 for other in ends):
                    continue   # already meets another member's end
                best = None
                for other_index, other in enumerate(lines):
                    if other_index == index:
                        continue
                    distance, _, nearest = _closest(point, other['a'], other['b'])
                    reach = 0.5 * max(other['section'].cy, other['section'].cz) * 2.0 + 0.002
                    if distance <= reach and (best is None or distance < best[0]):
                        best = (distance, nearest)
                if best is not None:
                    line[end] = best[1]

    def link(self, connectors: list[dict], joints: str) -> None:
        """Carry load from member to member where a weld bead or a plate touches them: a stiff, weightless link between the nearest points of their
        centre lines. Connectors that touch each other (a bead on a plate, a bead on another bead) work as one. With joints "touching", members whose
        outsides touch are linked too, welded or not."""
        tolerance = 0.001
        reach = [max(line['section'].cy, line['section'].cz) + tolerance for line in self.lines]   # the most a surface can be from the centre line: a necessary condition only
        done: set = set()

        def touches(index: int, points: np.ndarray) -> bool:
            """Do the points touch the member's own surface (within 1.5 mm)? Where the member has no triangles, the reach is all there is to go on."""
            surface = self.surfaces.get(self.lines[index].get('part'))
            return True if surface is None else distance_to_surface(points, surface) <= tolerance + 0.0005

        def attach(first: int, second: int, spread: bool = False) -> bool:
            if first == second or (min(first, second), max(first, second)) in done or self.lines[first].get('part') == self.lines[second].get('part'):
                return False
            gap, p, q = _segment_gap(self.lines[first]['a'], self.lines[first]['b'], self.lines[second]['a'], self.lines[second]['b'])
            done.add((min(first, second), max(first, second)))
            # a rigid tie between the two nearest points (no weight, no stiffness of its own); where the lines already cross or meet the two points are one node, and the
            # frame splits both lines there, which is the joint. Members that cross away from their ends are joined by this too.
            if spread:   # two members that lie side by side are held along their length, not at one point where they could turn about it
                a1, b1, a2, b2 = self.lines[first]['a'], self.lines[first]['b'], self.lines[second]['a'], self.lines[second]['b']
                d1, d2 = b1 - a1, b2 - a2
                length1 = float(np.linalg.norm(d1))
                if length1 > 1e-9 and abs(float(d1 @ d2)) > 0.99 * length1 * float(np.linalg.norm(d2)):
                    along = sorted(float((point - a1) @ d1) / length1 ** 2 for point in (a2, b2))
                    low, high = max(0.0, along[0]), min(1.0, along[1])
                    if (high - low) * length1 > 0.02:
                        for fraction in (low, high):
                            point = a1 + d1 * fraction
                            self.ties.append({'p': point, 'q': _closest(point, a2, b2)[2], 'axis': None, 'weld': True})
                        return True
            self.ties.append({'p': p, 'q': q, 'axis': None, 'weld': True})
            return True
        touched = []
        for connector in connectors:
            hit = set()
            for index, line in enumerate(self.lines):
                direction = line['b'] - line['a']
                length2 = float(direction @ direction)
                if length2 < 1e-18:
                    continue
                t = np.clip(((connector['points'] - line['a']) @ direction) / length2, 0.0, 1.0)
                nearest = line['a'] + t[:, None] * direction
                if float(np.min(np.linalg.norm(connector['points'] - nearest, axis=1))) <= reach[index] and touches(index, connector['points']):
                    hit.add(index)
            touched.append(hit)
        bodies = sum(1 for connector in connectors if connector['kind'] == 'body')
        if joints == 'bodies' and bodies:
            self.notes.append(f'{bodies} non-member solid(s) are treated as rigid bodies that tie every member they touch. A real hinge, bolt or sliding fit is not rigid, so the frame is stiffer here than in life: deflections are lower bounds and stresses may be low.')
        parent = list(range(len(connectors)))

        def find(item):
            while parent[item] != item:
                parent[item] = parent[parent[item]]
                item = parent[item]
            return item
        for i in range(len(connectors)):
            for j in range(i + 1, len(connectors)):
                a, b = connectors[i], connectors[j]
                if np.any(a['low'] - tolerance > b['high']) or np.any(b['low'] - tolerance > a['high']):
                    continue
                if float(np.min(np.linalg.norm(a['points'][::max(1, len(a['points']) // 60), None, :] - b['points'][None, ::max(1, len(b['points']) // 60), :], axis=2))) <= tolerance + 0.0005:
                    parent[find(i)] = find(j)
        clusters: dict = {}
        for index, hit in enumerate(touched):
            clusters.setdefault(find(index), set()).update(hit)
        links = sum(1 for members in clusters.values() if len(members) >= 2 for other in sorted(members)[1:] if attach(sorted(members)[0], other))
        if joints == 'touching':
            count = len(self.lines)
            for i in range(count):
                for j in range(i + 1, count):
                    gap, _, _ = _segment_gap(self.lines[i]['a'], self.lines[i]['b'], self.lines[j]['a'], self.lines[j]['b'])
                    if gap > reach[i] + reach[j]:
                        continue
                    other = self.surfaces.get(self.lines[j].get('part'))
                    mine = self._cloud(i)
                    if other is not None and mine is not None and distance_to_surface(mine, other) > tolerance + 0.0005:
                        continue   # the centre lines are close but the solids are not: a flat bar beside a tube
                    if attach(i, j, spread=True):
                        links += 1
        links = sum(1 for tie in self.ties if tie.get('weld'))
        if links:
            self.notes.append(f'{links} link(s) join members that a weld bead, plate{" or body" if joints == "bodies" else ""} touches{" or that touch each other" if joints == "touching" else ""}: stiff and weightless, so the load path runs member, weld, member. Weld strength is not checked.')
        elif connectors and joints != 'touching':
            self.notes.append('Weld beads and plates were found but none touches two different members, so they join nothing.')

    def _cloud(self, index: int):
        """Points on the surface of the member a line belongs to, or None."""
        cloud = self.clouds.get(self.lines[index].get('part'))
        return cloud if cloud is not None and len(cloud) else None

    def pin(self, pins: list[dict], mode: str) -> None:
        """A bolt, screw or pin that passes through two members holds them together: a tie between the points of their centre lines nearest to it. In mode
        "pins" the members may turn about the fastener's axis (a hinge); in mode "rigid" they may not (a bolted flange)."""
        if not pins or mode == 'off':
            return
        reach = [max(line['section'].cy, line['section'].cz) + 0.0015 for line in self.lines]
        made = 0
        for pin in pins:
            hits = []
            for index, line in enumerate(self.lines):
                if line.get('link'):
                    continue
                direction = line['b'] - line['a']
                length2 = float(direction @ direction)
                if length2 < 1e-18:
                    continue
                t = np.clip(((pin['points'] - line['a']) @ direction) / length2, 0.0, 1.0)
                gap = np.linalg.norm(pin['points'] - (line['a'] + t[:, None] * direction), axis=1)
                if float(gap.min()) <= reach[index]:
                    surface = self.surfaces.get(line.get('part'))
                    if surface is not None and distance_to_surface(pin['points'], surface) > 0.002:   # near the centre line but not touching the solid
                        continue
                    hits.append((index, line['a'] + float(t[int(np.argmin(gap))]) * direction))
            parts = {}
            for index, point in hits:
                parts.setdefault(self.lines[index].get('part'), (index, point))
            members = list(parts.values())
            for index, point in members[1:]:
                first_point = members[0][1]
                if float(np.linalg.norm(point - first_point)) < 1e-4:
                    continue
                self.ties.append({'p': first_point, 'q': point, 'axis': pin['axis'] if mode == 'pins' else None})
                made += 1
        if made:
            self.notes.append(f'{made} fastener joint(s) hold members together at the nearest points of their centre lines, {"free to turn about the fastener axis" if mode == "pins" else "rigidly"}. The offset between the two lines and the fastener\'s strength are not modelled.')

    def pieces(self, frame: beam.Frame) -> list[list[str]]:
        """The groups of members that are connected to each other in a frame, as lists of member names, largest first."""
        parent = list(range(len(frame.nodes)))

        def find(item):
            while parent[item] != item:
                parent[item] = parent[parent[item]]
                item = parent[item]
            return item
        for member in frame.members:
            parent[find(member.a)] = find(member.b)
        for a, b, _ in frame.ties:
            parent[find(a)] = find(b)
        groups: dict = {}
        for member in frame.members:
            groups.setdefault(find(member.a), []).append(member.name)
        return sorted(([sorted(set(names))] [0] for names in groups.values()), key=len, reverse=True)

    def frame(self, segments: int = 4) -> tuple[beam.Frame, list[dict]]:
        """The solver frame, and for each solver member the line it came from. Members are split at every joint that touches their interior."""
        points: list[np.ndarray] = []

        def node(point):
            for number, existing in enumerate(points):
                if np.linalg.norm(existing - point) < 1e-4:
                    return number
            points.append(point.copy())
            return len(points) - 1
        for line in self.lines:
            node(line['a'])
            node(line['b'])
        for tie in self.ties:
            node(tie['p'])
            node(tie['q'])
        frame, origin = beam.Frame(), []
        frame.nodes = []
        for point in list(points):
            frame.node(point)
        for line in self.lines:
            cuts = [0.0, 1.0]
            for number, point in enumerate(points):
                distance, t, _ = _closest(point, line['a'], line['b'])
                if distance < 1e-4 and 1e-4 < t < 1 - 1e-4:
                    cuts.append(t)
            cuts = sorted(set(round(value, 9) for value in cuts))
            previous = node(line['a'])
            for t in cuts[1:]:
                current = node(line['a'] + (line['b'] - line['a']) * t)
                if current >= len(frame.nodes):
                    frame.node(points[current])
                frame.member(previous, current, line['section'], line['material'], line['name'])
                origin.append(line)
                previous = current
        for tie in self.ties:
            first, second = node(tie['p']), node(tie['q'])
            if first != second:   # the same node: the lines already meet there, and were split there
                frame.tie(first, second, tie['axis'])
        return frame.subdivided(segments), [row for row in origin for _ in range(segments)]


def attach(frame: beam.Frame, assembly: 'Assembly', case: dict) -> None:
    """Put a load case on a frame: supports and loads at the joints nearest their points, or at a point inserted on a member."""
    tolerance = case['tolerance']

    def locate(point, what: str) -> int:
        target = np.asarray(point, dtype=float)
        best, where = None, None
        for number, node in enumerate(frame.nodes):
            distance = float(np.linalg.norm(node - target))
            if best is None or distance < best:
                best, where = distance, number
        if best is not None and best <= tolerance:
            if best > 1e-3:   # say so: the moment arm changes (audit SIM-009)
                assembly.notes.append(f'{what} at ({point[0]:g}, {point[1]:g}, {point[2]:g}) was moved {best * 1000:.0f} mm to the nearest joint.')
            return where
        raise ValueError(f'{what} at ({point[0]:g}, {point[1]:g}, {point[2]:g}) is {best * 1000:.0f} mm from the nearest joint and not on a member (tolerance {tolerance * 1000:g} mm). '
                         'Move the point onto the structure, or raise the tolerance.')
    for row in case['supports']:
        frame.support(locate(row['at'], 'The support'), tuple(bool(item) for item in row['dofs']))
    for row in case['loads']:
        frame.load(locate(row['at'], 'The load'), tuple(row['force']), tuple(row['moment']))
    for row in case.get('line_loads') or []:   # every member lying on the segment gets the load (audit SIM-010)
        start, end = (np.asarray(p, dtype=float) for p in row['along'])
        hit = 0
        for number, member in enumerate(frame.members):
            ends = [_closest(frame.nodes[n], start, end) for n in (member.a, member.b)]
            if all(distance <= tolerance for distance, _t, _p in ends):
                frame.line_load(number, row['per_metre'])
                hit += 1
        if not hit:
            raise ValueError(f'The line load from {tuple(round(v, 3) for v in start)} to {tuple(round(v, 3) for v in end)} lies on no member (tolerance {tolerance * 1000:g} mm).')
    frame.gravity = case['gravity']


def _keep_loaded_pieces(frame: beam.Frame) -> tuple[beam.Frame, int]:
    """The frame without the connected groups that hold neither a support nor a load; those carry nothing and would only make it a mechanism."""
    parent = list(range(len(frame.nodes)))

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item
    for member in frame.members:
        parent[find(member.a)] = find(member.b)
    for a, b, _ in frame.ties:
        parent[find(a)] = find(b)
    anchored = {find(node) for node in [*frame.supports, *frame.loads]}
    keep = [member for member in frame.members if find(member.a) in anchored]
    if len(keep) == len(frame.members) or not keep:
        return frame, 0
    used = sorted({node for member in keep for node in (member.a, member.b)})
    renumber = {old: new for new, old in enumerate(used)}
    out = beam.Frame()
    out.gravity = frame.gravity
    out.nodes = [frame.nodes[old] for old in used]
    out.members = [beam.Member(renumber[m.a], renumber[m.b], m.section, m.material, m.name, m.roll) for m in keep]
    out.supports = {renumber[node]: value for node, value in frame.supports.items() if node in renumber}
    out.loads = {renumber[node]: value for node, value in frame.loads.items() if node in renumber}
    out.ties = [(renumber[a], renumber[b], axis) for a, b, axis in frame.ties if a in renumber and b in renumber]
    return out, len(frame.members) - len(keep)


def split_for_points(assembly: 'Assembly', case: dict) -> None:
    """Insert a joint where a support or load falls along a member, so it can be placed there."""
    tolerance = case['tolerance']
    points = [row['at'] for row in [*case['supports'], *case['loads']]] + [end for row in case.get('line_loads') or [] for end in row['along']]
    for at in points:
        point = np.asarray(at, dtype=float)
        for line in list(assembly.lines):
            distance, t, nearest = _closest(point, line['a'], line['b'])
            if distance <= tolerance and 1e-3 < t < 1 - 1e-3 and min(np.linalg.norm(nearest - line['a']), np.linalg.norm(nearest - line['b'])) > tolerance:
                assembly.lines[:] = [row for row in assembly.lines if row is not line]   # by identity: comparing two lines compares their numpy arrays
                first, second = dict(line, b=nearest), dict(line, a=nearest)
                assembly.lines += [first, second]
                break


def analyse(meshes: list[dict], root, case: dict, default_material: str | None = None, joints: str = 'welds', fasteners: str = 'off', mesh_check: bool = False) -> dict:
    """Run a load case on the model's weldment members. Returns the solver's headline numbers and the notes that qualify them.
    mesh_check: solve again with every member in twice as many pieces and report how much the largest stress changed (audit SIM-011)."""
    assembly = Assembly.from_meshes(meshes, root, default_material, joints, fasteners)
    split_for_points(assembly, case)
    frame, origin = assembly.frame(case['segments'])
    attach(frame, assembly, case)
    frame, dropped = _keep_loaded_pieces(frame)
    if dropped:
        assembly.notes.append(f'{dropped} member(s) in pieces with no support and no load are left out: they carry nothing in this case (and without a support they could not be solved).')
    pieces = assembly.pieces(frame)
    if len(pieces) > 1:
        assembly.notes.append(f'The members form {len(pieces)} separate pieces ({len(pieces[0])} members in the largest); load cannot pass between them. Weld them, or analyse with joints "touching".')
    try:
        result = frame.solve()
    except beam.Unstable as error:
        if len(pieces) > 1:   # the likely cause, said plainly
            raise beam.Unstable(f'{error} The members form {len(pieces)} separate pieces ({len(pieces[0])} members in the largest), and a piece with no support is a mechanism: weld them, or analyse with joints "touching".') from error
        raise
    worst = result.members[result.max_stress_member]
    at = {tuple(np.round(node, 4)) for node in frame.nodes}   # the members that were solved are those whose ends are joints of the solved frame (by place: two members may share a label)
    solved = [row for row in assembly.lines if tuple(np.round(row['a'], 4)) in at and tuple(np.round(row['b'], 4)) in at]   # pieces left out carry no load, and their weight is not applied, so it is not counted
    mesh_change = None
    if mesh_check:
        finer = frame.subdivided(2)
        try:
            again = finer.solve(buckling=False)
            mesh_change = abs(again.max_von_mises - result.max_von_mises) / max(result.max_von_mises, 1e-30)
            assembly.notes.append(f'Mesh check: twice as many pieces change the largest stress by {mesh_change * 100:.2g} %.')
        except beam.Unstable:
            pass
    return {'result': result, 'assembly': assembly, 'frame': frame, 'pieces': len(pieces), 'mesh_change': mesh_change, 'members': len({row['name'].split(' / ')[0] + str(row.get('part')) for row in solved}), 'nodes': len(frame.nodes), 'worst_member': worst['name'],
            'notes': assembly.notes, 'mass': sum(row['material'].density * row['section'].area * float(np.linalg.norm(row['b'] - row['a'])) for row in solved)}
