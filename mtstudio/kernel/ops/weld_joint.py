"""Two parts of an assembly welded together (language/mt_weld_lines: `weld tube to plate size 4 mm;`).

    weldJoint    the beads along every free edge where a body of one part touches a body of the other, each bead as weldAtContact lays it. Nothing
                 is moved. Beads and flat patterns among the bodies are passed over, so a welded assembly can be welded into a larger one.
"""
from __future__ import annotations

from mtstudio.kernel.geometry_kernel import _routing

FIRST = '. A weld moves no part: put one onto the other first, such as fix rib.bottom on plate.top; and weld them after'
NEAR = 5e-5      # metres: boxes further apart than this cannot touch


def _bodies(items):
    return [item for item in items or [] if isinstance(item, dict) and 'Weld size' not in (item.get('properties') or {})
            and not (isinstance(item.get('sheet'), dict) and item['sheet'].get('flat'))]


def _box(solid):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_kernel import build_shape, spec_of
    box = Bnd_Box()
    BRepBndLib.Add_s(build_shape(spec_of(solid)), box)
    box.Enlarge(NEAR)
    return box


def op_weld_joint(raw):
    from mtstudio.kernel.geometry_contact_weld import NO_CONTACT
    from mtstudio.kernel.geometry_kernel import KERNEL
    lay = KERNEL['weldAtContact'][3]      # with its options (simple, colour)
    sides = [_bodies(raw.get(port)) for port in ('solidsA', 'solidsB')]
    if not all(sides):
        raise ValueError('A weld joins two parts: one of them has no body')
    given = {port: raw[port] for port in ('size', 'process', 'material', 'colour', 'simple', 'avoid') if raw.get(port) is not None}
    several = len(sides[0]) * len(sides[1]) > 1
    boxes = [[_box(solid) for solid in side] for side in sides] if several else None
    beads = []
    for i, a in enumerate(sides[0]):
        for j, b in enumerate(sides[1]):
            if several and boxes[0][i].IsOut(boxes[1][j]):
                continue
            try:
                first = lay({**given, 'solidA': a, 'solidB': b, 'index': 0})
            except ValueError as error:
                if str(error) != NO_CONTACT:
                    raise
                continue
            beads.append(first['solid'])
            beads += [lay({**given, 'solidA': a, 'solidB': b, 'index': index})['solid'] for index in range(1, first['count'])]
    if not beads:
        raise ValueError(NO_CONTACT + FIRST)
    return {'beads': beads, 'count': len(beads)}


PORTS = {'solidsA': 'List<Solid>', 'solidsB': 'List<Solid>', 'size': 'Length', 'process': 'String', 'material': 'String', 'colour': 'String',
         'simple': 'Boolean', 'avoid': 'List<Solid>'}
KERNEL_OPS = {
    'weldJoint': (PORTS, {'beads': 'List<Solid>', 'count': 'Integer'}, _routing(*PORTS), op_weld_joint,
                  'Two parts of an assembly held together by fillet welds along the edges where they touch'),
}
