"""A mate of the assembly that moves a part inside a sub-assembly, not the whole of it (gap audit 2026-12-13, AS-008).

The part is held in the sub-assembly by mates of its own (`holds`, kernel/mates_together). They are solved here together with one more, onto a part of
this assembly, and the pose found goes to the sub-assembly as the start of the mate that holds the part: the mate then has nothing left to move. Only that
part moves. Where its own mates do not let it reach, the step says so."""
from __future__ import annotations

KINDS = ('coincident', 'concentric', 'parallel')


def _side(solid, name, near, whose):
    from mtstudio.kernel import named_faces as nf
    from mtstudio.kernel.geometry_kernel import _point
    found = nf.find(solid, name, list(_point(near, 'near')) if near else None)
    if found is None:
        raise ValueError(f'{whose} has no face called {name} any more. It has: {nf.there(solid)}')
    return {key: value for key, value in found.items() if key != 'maker'}


def _own_side(raw, part, whose):
    """The face on the part where the part stands. Its name was read on the part as the sub-assembly's file draws it: turned by this mate, a side that was the
    front is none any more, so the face is found there and goes along (2026-12-14)."""
    from mtstudio.kernel.geometry_mate_check import _rigid_base
    from mtstudio.kernel.geometry_mechanism import move_entity
    drawn = raw.get('drawn')
    if not isinstance(drawn, dict):
        return _side(part, raw['face'], raw.get('near'), whose)
    return move_entity(_side(drawn, raw['face'], raw.get('near'), whose), _rigid_base(part)[1].Multiplied(_rigid_base(drawn)[1].Inverted()))


def op_mate_inside(raw):
    from OCP.gp import gp_Trsf
    from mtstudio.kernel.geometry_kernel import _trsf_of
    from mtstudio.kernel.geometry_mechanism import move_entity, solve_constraint
    from mtstudio.kernel.mates_together import BROKEN, HELD, _errors, asked, moved, together
    from mtstudio.kernel.named_faces import own_shape
    from mtstudio.kernel.ops.part_link import MOVES, _called
    label, part, onto = str(raw.get('label') or 'The mate'), raw['part'], raw['onto']
    kind, flip = str(raw.get('kind') or 'coincident'), bool(raw.get('flip'))
    if kind not in KINDS:
        raise ValueError(f'{label}: kind is one of {", ".join(KINDS)}')
    whose = _called(part)
    spec, pose = own_shape(part)
    paths = [str((link or {}).get('instance_path') or '') for link in part.get('mt_call_chain') or []]
    outer = min(paths, key=lambda path: path.count('.'), default='').rpartition('.')[0]      # the file this mate is in
    holds = [row for key in ('holds_inside', 'holds') for row in part.get(key) or [] if str(row.get('level') or '').rpartition('.')[0] == outer]
    if not holds or not isinstance(spec, dict) or spec.get('op') != 'transform':
        raise ValueError(f'{label}: no mate inside {whose} holds that part, so there is nothing to move it along')
    back = pose.Inverted()      # everything in the coordinates of the sub-assembly, where its own mates are written
    a, b = move_entity(_own_side(raw, part, whose), back), move_entity(_side(onto, raw['ontoFace'], raw.get('ontoNear'), _called(onto)), back)
    inside = moved(holds, back)
    if max(_errors(inside)) > HELD:      # moved, copied or patterned in there after its mates
        raise ValueError(f'{label}: the mates inside {whose} do not hold that part where it stands, so they cannot say where it may go')
    ask = asked(kind, a, b, 0.0, 0.0, flip)
    if max(_errors([ask])) <= BROKEN:      # met already, to the solver's own error
        move = gp_Trsf()
    else:
        if raw.get('check'):
            raise ValueError(f'{label}: {MOVES.replace("the part", "the other part").replace("link", "mate")}, so the two ask for each other. Mate the other part to something else')
        move = together(inside, ask, solve_constraint(a, b, kind, 0.0, 0.0, flip, None))
        if max(_errors(moved([*inside, ask], move))) > HELD:
            raise ValueError(f'{label}: the mates inside {whose} do not let that part reach {raw["ontoFace"]} of {_called(onto)}. Only the part itself moves, not the ones it is mated to')
    start = move.Multiplied(_trsf_of(spec))
    return {'start': [start.Value(row, col) for row in (1, 2, 3) for col in (1, 2, 3, 4)]}


INPUTS = {'part': 'Solid', 'face': 'String', 'near': 'Point', 'onto': 'Solid', 'ontoFace': 'String', 'ontoNear': 'Point', 'kind': 'String', 'flip': 'Boolean',
          'check': 'Boolean', 'drawn': 'Solid', 'label': 'String'}
KERNEL_OPS = {'mateInside': (INPUTS, {'start': 'List<Real>'}, {name: 'inputs.' + name for name in INPUTS}, op_mate_inside,
                             'A part inside a sub-assembly moved as far as its own mates allow until a face of it meets a part outside')}
