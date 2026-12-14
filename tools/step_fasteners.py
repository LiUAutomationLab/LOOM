"""The surface-only bodies of a STEP assembly (the fasteners: each a closed shell, not a solid) become solids, and identical ones become copies of
one shared solid, so a few hundred of them cost a few dozen solids to read and to mesh.

    python tools/step_fasteners.py "<assembly>.stp" "<project>/reference"

Writes Fasteners.step (one solid per distinct fastener) and Fasteners.json (for each fastener: which solid, and the 3x4 matrix, in mm, that
places it), which the ImportStepCopies module reads. A fastener that matches no other is its own solid.
"""
import json
import math
import sys
from pathlib import Path

import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import step_parts as sp
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Trsf
from OCP.Interface import Interface_Static
from OCP.ShapeFix import ShapeFix_Solid
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_SHELL, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.XCAFDoc import XCAFDoc_DocumentTool

TOLERANCE = 0.02      # mm: a copy must lie on its solid this closely, else it is kept as a solid of its own


def frame(solid):
    """Centre of mass, the three principal axes (right-handed, as columns) and the moments of inertia."""
    props = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(solid, props)
    centre = props.CentreOfMass()
    principal = props.PrincipalProperties()
    axes = [principal.FirstAxisOfInertia(), principal.SecondAxisOfInertia(), principal.ThirdAxisOfInertia()]
    matrix = numpy.array([[a.X() for a in axes], [a.Y() for a in axes], [a.Z() for a in axes]])
    if numpy.linalg.det(matrix) < 0:
        matrix[:, 2] *= -1
    moments = principal.Moments()
    return numpy.array([centre.X(), centre.Y(), centre.Z()]), matrix, sorted(moments), props.Mass()


def vertices(solid):
    explorer, rows = TopExp_Explorer(solid, TopAbs_VERTEX), []
    while explorer.More():
        point = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
        rows.append((point.X(), point.Y(), point.Z()))
        explorer.Next()
    return numpy.unique(numpy.round(numpy.array(rows), 6), axis=0)


def misfit(moved, target):
    """The largest distance from a vertex of `target` to the nearest vertex of `moved` (both are point arrays)."""
    worst = 0.0
    for start in range(0, len(target), 64):
        chunk = target[start:start + 64]
        distance = numpy.sqrt(((chunk[:, None, :] - moved[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
        worst = max(worst, float(distance.max()))
    return worst


def rotation(axis, degrees):
    a = numpy.asarray(axis, dtype=float)
    a /= numpy.linalg.norm(a)
    s, c = math.sin(math.radians(degrees)), math.cos(math.radians(degrees))
    k = numpy.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return numpy.eye(3) * c + s * k + (1 - c) * numpy.outer(a, a)


def placement(prototype, body):
    """The 3x4 matrix that carries `prototype` onto `body`, or None when no rigid motion does (checked on the vertices)."""
    cp, rp, mp, _ = prototype['frame']
    cb, rb, mb, _ = body['frame']
    signs = [numpy.diag(s) for s in ((1, 1, 1), (-1, -1, 1), (-1, 1, -1), (1, -1, -1))]
    spin = [0.0]
    if abs(mb[0] - mb[1]) < 1e-3 * mb[1] or abs(mb[1] - mb[2]) < 1e-3 * mb[2]:     # a symmetric body: its axes about the symmetry axis are arbitrary
        spin = list(numpy.arange(0, 360, 3.0))
    if abs(mb[0] - mb[2]) < 1e-3 * mb[2]:
        return None
    symmetry_axis = 2 if abs(mb[0] - mb[1]) < 1e-3 * mb[1] else 0 if abs(mb[1] - mb[2]) < 1e-3 * mb[2] else None
    sample = prototype['vertices'][:: max(1, len(prototype['vertices']) // 40)]
    best = None
    for sign in signs:
        for angle in spin:
            turn = rotation(rb[:, symmetry_axis], angle) if symmetry_axis is not None else numpy.eye(3)
            matrix = turn @ rb @ sign @ rp.T
            moved = (sample - cp) @ matrix.T + cb
            error = misfit(body['vertices'], moved)
            if best is None or error < best[0]:
                best = (error, matrix, angle, sign)
    if best is None or best[0] > 2.0:
        return None
    error, matrix, angle, sign = best
    if len(spin) > 1:      # refine the spin
        for fine in numpy.arange(angle - 3, angle + 3.01, 0.25):
            turn = rotation(rb[:, symmetry_axis], fine)
            candidate = turn @ rb @ sign @ rp.T
            moved = (sample - cp) @ candidate.T + cb
            e = misfit(body['vertices'], moved)
            if e < error:
                error, matrix = e, candidate
    full = (prototype['vertices'] - cp) @ matrix.T + cb
    if misfit(full, body['vertices']) > TOLERANCE or misfit(body['vertices'], full) > TOLERANCE:
        return None
    return numpy.hstack([matrix, (cb - matrix @ cp)[:, None]])


def collect(source):
    document = TDocStd_Document(TCollection_ExtendedString('doc'))
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    reader.ReadFile(source)
    reader.Transfer(document)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    solids = []

    def walk(label, place):
        for ref in sp._children(label):
            if not tool.IsComponent_s(ref):
                continue
            target = TDF_Label()
            tool.GetReferredShape_s(ref, target)
            total = place.Multiplied(tool.GetLocation_s(ref).Transformation())
            if tool.IsAssembly_s(target):
                walk(target, total)
                continue
            shape = tool.GetShape_s(target)
            if sp._solid_count(shape) == 0:
                explorer = TopExp_Explorer(shape, TopAbs_SHELL)
                while explorer.More():
                    solid = BRepBuilderAPI_MakeSolid(TopoDS.Shell(explorer.Current())).Solid()
                    fix = ShapeFix_Solid(solid)
                    fix.Perform()
                    solids.append(fix.Solid().Moved(TopLoc_Location(total)))
                    explorer.Next()

    for label in sp._children(tool.BaseLabel()):
        if tool.IsFree_s(label):
            walk(label, gp_Trsf())
    return solids


def main(source, out_dir):
    solids = collect(source)
    if not solids:
        print('no surface-only bodies')
        return
    bodies = []
    for solid in solids:
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(solid, props)
        frame_ = frame(solid)
        bodies.append({'solid': solid, 'frame': frame_, 'area': props.Mass(), 'vertices': None})
    groups = {}
    for number, body in enumerate(bodies):
        key = (round(body['frame'][3], 1), round(body['area'], 0))
        groups.setdefault(key, []).append(number)
    prototypes, instances = [], [None] * len(bodies)
    for members in groups.values():
        pool = list(members)
        while pool:
            first = pool.pop(0)
            bodies[first]['vertices'] = vertices(bodies[first]['solid'])
            kind = len(prototypes)
            prototypes.append(first)
            instances[first] = {'type': kind, 'matrix': numpy.hstack([numpy.eye(3), numpy.zeros((3, 1))]).tolist()}
            rest = []
            for other in pool:
                bodies[other]['vertices'] = vertices(bodies[other]['solid'])
                matrix = placement(bodies[first], bodies[other])
                if matrix is None:
                    rest.append(other)
                else:
                    instances[other] = {'type': kind, 'matrix': matrix.tolist()}
            pool = rest
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    for number in prototypes:
        builder.Add(compound, bodies[number]['solid'])
    writer = STEPControl_Writer()
    Interface_Static.SetCVal_s('write.step.unit', 'MM')
    writer.Transfer(compound, STEPControl_AsIs)
    writer.Write(str(out / 'Fasteners.step'))
    (out / 'Fasteners.json').write_text(json.dumps({
        'source': Path(source).name, 'unit': 'mm',
        'types': [{'volume_mm3': round(bodies[n]['frame'][3], 3), 'copies': sum(1 for i in instances if i['type'] == k)} for k, n in enumerate(prototypes)],
        'instances': [{'type': i['type'], 'matrix': [[round(v, 9) for v in row] for row in i['matrix']]} for i in instances]}, indent=0), encoding='utf-8')
    print(f'{len(bodies)} fasteners: {len(prototypes)} distinct solids, {len(bodies) - len(prototypes)} are copies')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
