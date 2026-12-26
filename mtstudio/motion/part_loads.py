"""Every force on one part at one moment of a Joint forces run (dynamics.py), in the directions of the part as it is drawn, and the face each force goes in at.

The part is a rigid body while it moves. On it work the part it hangs on, the parts that hang on it, the joints that close a ring, springs, loads, its weight
and what its own acceleration asks. Together they are in balance at every moment, so a stress study needs no support.

A face is suggested only where the shapes say it: the hole or pin on the joint's axis. Where they do not, `face` is None and the person picks it.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

KEPT = 3
_runs: dict = {}              # (library, model) -> the last run
ANGLE, OFF = math.radians(0.3), 5e-5      # how exactly a hole lies on the axis of a joint: radians, metres
PLAY = (5e-4, 0.05)           # a pin in its hole: at most this much smaller, metres or share of the radius


def stamp(root, source_path) -> str:
    """The text of the model and of every other model file of its project; reports are not models."""
    parts, root = Path(source_path).parts, Path(root)
    files = sorted(p for p in (root / parts[0] / parts[1]).rglob('*.mt') if p == root / source_path or not {'Documents', 'Studies'} & set(p.relative_to(root).parts[2:-1])) if len(parts) > 2 else [root / source_path]
    said = hashlib.sha256()
    for path in files:
        said.update(path.relative_to(root).as_posix().encode() + b'\0' + path.read_bytes() + b'\0')
    return said.hexdigest()


def keep(root, source_path, params, meshes, found, one) -> str:
    model = stamp(root, source_path)
    name = hashlib.sha256((model + json.dumps(params, sort_keys=True, default=str)).encode()).hexdigest()[:12]
    where = (str(Path(root)), source_path)
    _runs.pop(where, None)
    while len(_runs) >= KEPT:
        _runs.pop(next(iter(_runs)))
    _runs[where] = {'id': name, 'stamp': model, 'meshes': meshes, 'found': found, 'one': one}
    return name


def last(root, source_path) -> dict:
    kept = _runs.get((str(Path(root)), source_path))
    if not kept:
        raise ValueError('Run Joint forces on this model first: the forces on the part come from that run.')
    if kept['stamp'] != stamp(root, source_path):
        raise ValueError('The model was changed after this run. Run Joint forces again.')
    return kept


def label(kept, mesh) -> str:
    return str(kept['meshes'][mesh].get('label') or mesh.split('.')[-1])


def title(kept, body) -> str:
    first, more = label(kept, body['parts'][0]), len(body['parts']) - 1
    return f"{first} and {more} more" if more else first


def _body(kept, mesh) -> dict:
    body = next((b for b in kept['one']['run'].info['bodies'] if mesh in b['parts']), None)
    if body is None:
        raise ValueError(f'No part {mesh!r} in this run.')
    if body.get('fixed'):
        raise ValueError(f'{label(kept, mesh)} is held in this run, so its forces are not known. Choose a part that moves.')
    return body


def parts(kept) -> list:
    """What can be sent: every part that moves alone, and every group that moves as one, whose inner forces the run does not know. [{part (the first), label, time, count}],
    with the moment of the largest joint force on each."""
    out = []
    for body in kept['one']['run'].info['bodies']:
        if not body.get('fixed'):
            out.append({'part': body['parts'][0], 'label': title(kept, body), 'first': label(kept, body['parts'][0]), 'time': _largest(kept, body), 'count': len(body['parts'])})
    return out


def _links(kept, body):
    """The MuJoCo joints this body shares: [(name, the body whose own force it is, sign, other body)], its own first."""
    m, info = kept['one']['run'].model, kept['one']['run'].info
    number = {b['name']: m.body(b['name']).id for b in info['bodies'] if not b.get('fixed')}
    name = {value: key for key, value in number.items()}
    mine = number[body['name']]
    said = lambda b: m.joint(int(m.body_jntadr[b])).name
    rows = [(said(mine), mine, 1.0, name.get(int(m.body_parentid[mine])))]
    return mine, rows + [(said(b), b, -1.0, name[b]) for b in sorted(name) if int(m.body_parentid[b]) == mine]


def _rings(kept, body):
    one = kept['one']
    return [(loop, one['joints'].index(loop['name']), 1.0 if loop['bodies'][1] == body['name'] else -1.0, loop['bodies'][0] if loop['bodies'][1] == body['name'] else loop['bodies'][1])
            for loop in one['run'].info.get('loops') or [] if body['name'] in loop['bodies']]


def _largest(kept, body) -> float:
    one, (_, links) = kept['one'], _links(kept, body)
    sizes = [np.linalg.norm(one['states'][:, b, 21:24], axis=1) for _, b, _, _ in links] + [np.linalg.norm(one['force'][:, i], axis=1) for _, i, _, _ in _rings(kept, body)]
    return float(one['time'][int(np.max(sizes, axis=0).argmax())])


def moment(kept, mesh, time=None) -> dict:
    """Everything that works on the part at the moment of the run nearest `time` (none: the largest force in one of its joints)."""
    body, one = _body(kept, mesh), kept['one']
    run, info = one['run'], one['run'].info
    n = int(np.abs(one['time'] - (_largest(kept, body) if time is None else float(time))).argmin())
    mine, links = _links(kept, body)
    if mine in one['meeting'].get(n, ()):
        raise ValueError(f"{label(kept, mesh)} touches another part at {one['time'][n]:.4g} s. Contact forces are estimates, so they are not sent. Choose another moment.")
    state = one['states'][n]
    turn, where = state[mine][:9].reshape(3, 3), state[mine][9:12]
    own = lambda v: (turn.T @ np.asarray(v)).tolist()                       # a direction, in the part as drawn
    place = lambda p: turn.T @ (np.asarray(p) - where)                      # a point, in the part as drawn
    bodies = {b['name']: b['parts'] for b in info['bodies']}
    base = [key for b in info['bodies'] if b.get('fixed') for key in b['parts']]
    forces, m = [], run.model
    for name, b, sign, other in links:
        j = int(m.body_jntadr[b])
        force, torque = sign * state[b][21:24], sign * state[b][24:27]
        drawn, moved = np.array(m.jnt_pos[j]), state[b]
        at = moved[:9].reshape(3, 3) @ drawn + moved[9:12]
        axis = own(moved[:9].reshape(3, 3) @ np.array(m.jnt_axis[j]))
        slide = int(m.jnt_type[j]) == int(run.mj.mjtJoint.mjJNT_SLIDE)
        forces.append({'name': name, 'kind': 'joint', 'type': 'slider' if slide else 'revolute', 'at': place(at).tolist(), 'axis': axis, 'force': own(force), 'moment': own(torque - np.cross(at, force)),
                       'other': bodies[other] if other else base, 'several': int(m.body_jntnum[b]) > 1})
    for loop, i, sign, other in _rings(kept, body):
        forces.append({'name': loop['name'], 'kind': 'joint', 'type': 'revolute', 'at': list(loop['pos']), 'axis': list(loop['axis']), 'force': own(sign * one['force'][n, i]), 'moment': [0.0, 0.0, 0.0],
                       'other': bodies[other] if other else base, 'several': False})
    at_time = float(one['time'][n])
    for k, row in enumerate(run.given['loads'], 1):
        if row['body'] == body['name'] and row['from'] - 1e-12 <= at_time < row['to'] - 1e-12:
            vector = row['vector'].tolist() if row['frame'] == 'part' else own(row['vector'])
            forces.append({'name': f'load {k}', 'kind': 'load', 'at': row['at'].tolist(), 'force': vector if row['kind'] == 'force' else [0.0] * 3, 'moment': vector if row['kind'] == 'torque' else [0.0] * 3})
    for k, row in enumerate(run.given['springs']):
        if body['name'] in (row['a'], row['b']):
            ends = []
            for name, p in ((row['a'], row['pa']), (row['b'], row['pb'])):
                there = state[run.bid[name]] if name else None
                ends.append(p if there is None else there[:9].reshape(3, 3) @ p + there[9:12])
            way = (ends[1] - ends[0]) / max(float(np.linalg.norm(ends[1] - ends[0])), 1e-12)
            first = row['a'] == body['name']
            forces.append({'name': row['name'], 'kind': 'spring', 'at': (row['pa'] if first else row['pb']).tolist(), 'force': own((1 if first else -1) * one['pull'][n, k] * way), 'moment': [0.0] * 3})
    gravity = np.array(m.opt.gravity)
    motion = {'gravity': own(gravity), 'acceleration': own(state[mine][12:15] + gravity), 'spin': own(state[mine][15:18]), 'spin_up': own(state[mine][18:21])}
    return {'part': body['parts'][0], 'parts': list(body['parts']), 'label': title(kept, body), 'time': at_time, 'forces': forces, 'motion': motion, 'mass_kg': body['mass_kg'], 'run_id': kept['id'], 'stamp': kept['stamp']}


# ------------------------------------------------------------------ which face
def _faces(shape) -> list:
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    out, walk = [], TopExp_Explorer(shape, TopAbs_FACE)
    while walk.More():
        out.append(TopoDS.Face(walk.Current()))
        walk.Next()
    return out


def cylinders(shape) -> list:
    """The holes and pins of a solid: its round faces on one axis with one radius, together at least half way round. [{point, axis, radius, from, to, hole, faces}], metres."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    found = []
    for face in _faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        c = surface.Cylinder()
        line, p = c.Axis().Direction(), c.Location()
        axis, point = np.array([line.X(), line.Y(), line.Z()]), np.array([p.X(), p.Y(), p.Z()])
        low, high = surface.FirstVParameter(), surface.LastVParameter()
        hole = (face.Orientation() == TopAbs_REVERSED) == bool(c.Position().Direct())
        angle = surface.LastUParameter() - surface.FirstUParameter()
        for group in found:
            if group['hole'] == hole and abs(group['radius'] - c.Radius()) < 1e-6 and on_axis(group, point, axis):
                ends = [float((point + v * axis - group['point']) @ group['axis']) for v in (low, high)]
                group['spans'].append((min(ends), max(ends), angle))
                group['faces'].append(face)
                break
        else:
            found.append({'point': point, 'axis': axis, 'radius': c.Radius(), 'hole': hole, 'spans': [(low, high, angle)], 'faces': [face]})
    out = []
    for group in found:
        spans = group.pop('spans')
        length = max(high - low for low, high, _ in spans)
        if sum(angle * (high - low) for low, high, angle in spans) >= math.pi * length * 0.99:
            out.append({**group, 'from': min(low for low, _, _ in spans), 'to': max(high for _, high, _ in spans)})
    return out


def on_axis(group, point, axis) -> bool:
    away = np.asarray(point) - group['point']
    return float(np.linalg.norm(np.cross(group['axis'], axis))) < ANGLE and float(np.linalg.norm(np.cross(away, group['axis']))) < OFF


def _mates(one, other) -> bool:
    """A pin in its hole: on one axis, nearly one size, one inside the other over some length."""
    if one['hole'] == other['hole'] or not on_axis(one, other['point'], other['axis']):
        return False
    pin, hole = (other, one) if one['hole'] else (one, other)
    ends = [float((other['point'] + v * other['axis'] - one['point']) @ one['axis']) for v in (other['from'], other['to'])]
    return -1e-6 <= hole['radius'] - pin['radius'] <= max(PLAY[0], PLAY[1] * hole['radius']) and min(max(ends), one['to']) - max(min(ends), one['from']) > 1e-4


def _said(group) -> str:
    return f"{'hole' if group['hole'] else 'pin'} of {2000 * group['radius']:.4g} mm"


def face_of(group, why='') -> dict:
    middle = group['point'] + (group['from'] + group['to']) / 2 * group['axis']
    return {'cylinder': {'point': group['point'].tolist(), 'axis': group['axis'].tolist(), **{key: float(group[key]) for key in ('radius', 'from', 'to')}, 'hole': bool(group['hole'])},
            'part': group.get('part'), 'at': middle.tolist(), 'words': _said(group), 'why': why, 'faces': group['faces']}


def _covered(one, other) -> bool:
    """A round face with another part of the same group fitted tight on it: it is inside the group."""
    if one['hole'] == other['hole'] or abs(one['radius'] - other['radius']) > 1e-6 or not on_axis(one, other['point'], other['axis']):
        return False
    ends = [float((other['point'] + v * other['axis'] - one['point']) @ one['axis']) for v in (other['from'], other['to'])]
    return min(max(ends), one['to']) - max(min(ends), one['from']) > 1e-5


def suggest(row, shape, others, rounds=None) -> dict:
    """The face for one force: {face, why}; face None when the shapes do not say which. shape: one solid, or {part: solid} of a group."""
    rounds, shapes = rounds or cylinders, shape if isinstance(shape, dict) else {None: shape}
    if row['kind'] != 'joint':
        face = at_point(shapes, row['at'], rounds)
        return {'face': {**face, 'why': 'the whole face under the picked point'}, 'why': ''}
    if row.get('several'):
        return {'face': None, 'why': 'This part has more than one joint to the same part. Pick the face that carries the force.'}
    every = [{**c, 'part': key} for key, one in shapes.items() for c in rounds(one)]
    mine = [c for c in every if float(np.linalg.norm(np.cross(c['axis'], row['axis']))) < ANGLE and (row['type'] == 'slider' or on_axis(c, row['at'], row['axis']))]
    mine = [c for c in mine if not any(o['part'] != c['part'] and _covered(c, o) for o in every)]
    theirs = [c for other in others for c in rounds(other)]
    fits = [c for c in mine if any(_mates(c, other) for other in theirs)]
    if len(fits) == 1:
        return {'face': face_of(fits[0], 'it fits the other part of this joint'), 'why': ''}
    if row['type'] == 'revolute' and not fits and len(mine) == 1:
        return {'face': face_of(mine[0], 'the only round face on the axis of this joint'), 'why': ''}
    many = fits or mine
    return {'face': None, 'why': (f"{len(many)} round faces could carry this joint ({', '.join(_said(c) for c in many[:4])}). Pick the right one." if len(many) > 1 else
                                  'No hole or pin lies on the axis of this joint. Pick the face that carries the force.' if row['type'] == 'revolute' else 'Pick the face that slides.')}


def at_point(shape, at, rounds=None) -> dict:
    """The face a picked point is on: all of a hole or pin, all of a flat face, or one curved face."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.GeomLProp import GeomLProp_SLProps
    from OCP.gp import gp_Pnt
    vertex, shapes = BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, at))).Vertex(), shape if isinstance(shape, dict) else {None: shape}
    part, gaps = None, [math.inf]
    for key, one in shapes.items():      # the part of a group the point is on
        mine = [BRepExtrema_DistShapeShape(vertex, face).Value() for face in _faces(one)] if len(shapes) == 1 or BRepExtrema_DistShapeShape(vertex, one).Value() <= 5e-4 else [math.inf]
        if min(mine) < min(gaps):
            part, gaps = key, mine
    best = int(np.argmin(gaps))
    if gaps[best] > 5e-4:
        raise ValueError('That point is not on this part. Pick a face of the part itself.')
    shape = shapes[part]
    faces = _faces(shape)
    face = faces[best]
    for group in (rounds or cylinders)(shape):
        if any(face.IsSame(other) for other in group['faces']):
            return face_of({**group, 'part': part}, 'you picked it')
    surface = BRep_Tool.Surface_s(face)
    u, v = GeomAPI_ProjectPointOnSurf(gp_Pnt(*map(float, at)), surface).LowerDistanceParameters()
    way = GeomLProp_SLProps(surface, u, v, 1, 1e-9).Normal()
    normal, same = np.array([way.X(), way.Y(), way.Z()]), [face]
    flat = BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane
    if flat:      # as the solver takes a flat pick: every flat face on this plane
        for other in faces:
            kind = BRepAdaptor_Surface(other)
            if not other.IsSame(face) and kind.GetType() == GeomAbs_Plane:
                p = kind.Plane()
                d, o = p.Axis().Direction(), p.Location()
                if np.linalg.norm(np.cross(normal, [d.X(), d.Y(), d.Z()])) < 2e-4 and abs(normal @ (np.array([o.X(), o.Y(), o.Z()]) - at)) < 2e-5:
                    same.append(other)
    return {'part': part, 'at': list(map(float, at)), 'normal': normal.tolist(), 'words': 'flat face' if flat else 'curved face', 'why': 'you picked it', 'faces': same}


def picture(faces) -> dict:
    """The chosen faces as triangles for the 3D view."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    points, normals = [], []
    for face in faces:
        where = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, where)
        if mesh is None:
            BRepMesh_IncrementalMesh(face, 5e-4, False, 0.3, False)
            mesh = BRep_Tool.Triangulation_s(face, where)
        if mesh is None:
            continue
        move = where.Transformation()
        nodes = [mesh.Node(i + 1).Transformed(move) for i in range(mesh.NbNodes())]
        nodes = np.array([[p.X(), p.Y(), p.Z()] for p in nodes])
        for i in range(mesh.NbTriangles()):
            corners = nodes[[k - 1 for k in mesh.Triangle(i + 1).Get()]]
            if face.Orientation() == TopAbs_REVERSED:
                corners = corners[::-1]
            normal = np.cross(corners[1] - corners[0], corners[2] - corners[0])
            points += corners.ravel().tolist()
            normals += np.tile(normal / max(float(np.linalg.norm(normal)), 1e-30), 3).tolist()
    return {'positions': np.round(points, 7).tolist(), 'normals': np.round(normals, 5).tolist(), 'indices': list(range(len(points) // 3))}
