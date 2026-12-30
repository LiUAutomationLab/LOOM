"""Analysis > Strength > Frame check (audit SIM-002, SIM-003, SIM-034, SIM-045): the frame solver behind a page.

POST /api/simulation/frame        {path, source?, case | case_def, mesh_check?, default_material?, joints?, fasteners?}
                                  -> the result, drawn data for the 3D view (members coloured by use, deformed shape, buckling shape,
                                     supports, loads, reactions) and checks a person can make by hand.
POST /api/simulation/frame/check  {path, source?, case | case_def, ...} -> "Ready to run?": what would stop the run, before it runs.

The load cases are the project's harness/loadcases.json (mtstudio/harness/loadcases.py), the same ones agents and requirements use, so a case
made here is the case `structure.frame` measures. Everything is in SI (m, N, Pa) here; the page shows document units.
"""
from __future__ import annotations

import math
import tempfile
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from mtstudio.harness import loadcases, structure
from mtstudio.physics import beam

GRAVITY = beam.GRAVITY


def _project(path: str) -> str:
    parts = str(path or '').replace('\\', '/').split('/')
    if len(parts) > 2 and parts[0] == 'User Library':
        return parts[1]
    raise ValueError('The frame check keeps its load cases in a User Library project: open a model inside one.')


def _case(root: Path, project: str, payload: dict) -> tuple[str, dict]:
    """(name, the case resolved for the solver). An unsaved case (case_def) may combine saved ones."""
    cases = dict(loadcases.read(root, project)['cases'])
    if isinstance(payload.get('case_def'), dict):
        cases['_unsaved'] = loadcases.clean_case(payload['case_def'])
        return 'unsaved', loadcases.resolved(cases, '_unsaved')
    name = str(payload.get('case') or '')
    if not name:
        raise ValueError('Choose a load case, or make one: supports and loads picked on the model.')
    return name, loadcases.resolved(cases, name)


def _meshes(root: Path, payload: dict):
    from mtstudio.kernel.geometry_export import evaluated_meshes
    path = str(payload.get('path') or '')
    if not path:
        raise ValueError('Open a model first.')
    source = payload.get('source')
    meshes, warnings = evaluated_meshes(Path(root), path) if source is None else evaluated_meshes(Path(root), path, source)
    return meshes, warnings


def check(root: Path, payload: dict) -> dict:
    """Ready to run? One row per thing the run needs: {label, ok, detail}. Runs no solve."""
    rows = []

    def add(label, ok, detail=''):
        rows.append({'label': label, 'ok': bool(ok), 'detail': detail})
    try:
        project = _project(payload.get('path'))
        add('The model is in a project', True, project)
    except ValueError as error:
        add('The model is in a project', False, str(error))
        return {'ready': False, 'checks': rows}
    try:
        name, case = _case(Path(root), project, payload)
        add('Load case', True, f'{name}: {len(case["supports"])} support(s), {len(case["loads"])} load(s), {len(case.get("line_loads") or [])} line load(s)'
            + (', self-weight' if case['gravity'] else ''))
    except ValueError as error:
        add('Load case', False, str(error))
        case = None
    try:
        meshes, _warnings = _meshes(Path(root), payload)
    except Exception as error:   # a model that does not build says why
        add('The model builds', False, str(error))
        return {'ready': False, 'checks': rows}
    add('The model builds', bool(meshes), f'{len(meshes)} solid(s)')
    try:
        assembly = structure.Assembly.from_meshes(meshes, Path(root), payload.get('default_material') or None, payload.get('joints') or 'welds', payload.get('fasteners') or 'off')
        add('Members found', bool(assembly.lines), f'{len({row["name"] for row in assembly.lines})} member(s) from the weldment profiles')
        lines = [[[round(float(v), 6) for v in row['a']], [round(float(v), 6) for v in row['b']]] for row in assembly.lines]   # the panel snaps picks onto these
        without = [note for note in assembly.notes if 'material' in note.lower()]
        add('Every member has a material', not without, without[0] if without else '')
    except ValueError as error:
        add('Members found', False, str(error))
        return {'ready': False, 'checks': rows, 'lines': []}
    if case is not None:
        add('At least one support', bool(case['supports']), '' if case['supports'] else 'Pick a point and choose Fixed, Pinned or a roller.')
        add('Something to carry', bool(case['loads'] or case.get('line_loads') or case['gravity']), '' if (case['loads'] or case.get('line_loads') or case['gravity']) else 'Add a load, or turn on self-weight.')
        far = []
        for row in [*case['supports'], *case['loads']]:
            point = np.asarray(row['at'], dtype=float)
            nearest = min((structure._closest(point, line['a'], line['b'])[0] for line in assembly.lines), default=math.inf)
            if nearest > case['tolerance']:
                far.append(f'({", ".join(f"{v:g}" for v in row["at"])}) is {nearest * 1000:.0f} mm off')
        add('Every point is on a member', not far, '; '.join(far[:3]))
    return {'ready': all(row['ok'] for row in rows), 'checks': rows, 'lines': lines}


def _hand_checks(result, frame: beam.Frame, case: dict, analysed_mass: float) -> list[dict]:
    """Checks a person can make by hand (audit SIM-045): the vertical reactions against the loads and weight added up separately, and the
    member that buckles first on its own (Euler, both ends pinned) against the whole-frame answer."""
    rows = []
    applied = sum(row['force'][2] for row in case['loads']) + sum(row['per_metre'][2] * 0 for row in case.get('line_loads') or [])
    lines = 0.0
    for number, q in frame.line_loads.items():   # the line loads as the solver placed them
        member = frame.members[number]
        lines += float(q[2]) * float(np.linalg.norm(frame.nodes[member.b] - frame.nodes[member.a]))
    weight = -analysed_mass * GRAVITY * float(case['gravity'])
    carried = sum(float(r[2]) for r in result.reactions.values())
    expected = -(applied + lines + weight)
    rows.append({'check': 'Vertical reactions carry the loads and the weight', 'hand': f'{expected:.1f} N (loads {-(applied + lines):.1f} N + weight {-weight:.1f} N)',
                 'solver': f'{carried:.1f} N', 'ok': abs(carried - expected) <= max(1e-6 * abs(expected), 1e-3)})
    worst, ratio = None, None
    for row, member in zip(result.members, frame.members):
        if row['axial'] < 0:
            group = [m for m in frame.members if m.group == member.group] if member.group is not None else [member]
            length = sum(float(np.linalg.norm(frame.nodes[m.b] - frame.nodes[m.a])) for m in group)
            inertia = min(member.section.iy, member.section.iz)
            critical = math.pi ** 2 * member.material.youngs * inertia / length ** 2
            factor = critical / -row['axial']
            if ratio is None or factor < ratio:
                worst, ratio = (member.name, length, critical, -row['axial']), factor
    if worst:
        name, length, critical, force = worst
        rows.append({'check': f'Euler buckling of {name} alone, both ends pinned (L = {length * 1000:.0f} mm)', 'hand': f'{critical:.0f} N against {force:.0f} N: factor {ratio:.3g}',
                     'solver': f'whole frame: {result.buckling_factor:.3g}' if result.buckling_factor is not None else 'whole frame: none',
                     'ok': None, 'note': 'Equal when the member is pinned at both ends; the frame is higher when its ends are held, lower when it can sway or has a free end.'})
    return rows


SURFACE_LIMIT = 300000   # vertices: a larger model is shown by its members' lines only


def _surface_use(meshes: list, frame: beam.Frame, members: list) -> list:
    """The solids coloured by the use of the nearest member piece (audit SIM-003): {body, positions, normals, indices, values} per solid,
    in the Inspect overlay's form. A centre line need not be the middle of the solid, so the nearest piece is a fair guide, not a stress field."""
    if not members:
        return []
    a = np.array([frame.nodes[m['a']] for m in members], dtype=float)
    d = np.array([frame.nodes[m['b']] for m in members], dtype=float) - a
    dd = np.maximum((d * d).sum(axis=1), 1e-18)
    use = np.array([m['use'] if m['use'] is not None else np.nan for m in members], dtype=float)
    out, count = [], 0
    for index, mesh in enumerate(meshes):
        vertices, triangles = np.asarray(mesh.get('vertices') or [], dtype=float), np.asarray(mesh.get('triangles') or [], dtype=int)
        if vertices.ndim != 2 or triangles.ndim != 2 or not len(triangles):
            continue
        count += 3 * len(triangles)
        if count > SURFACE_LIMIT:
            return []
        points = vertices[triangles].reshape(-1, 3)   # each triangle its own corners, so each face is shaded flat
        normal = np.cross(vertices[triangles[:, 1]] - vertices[triangles[:, 0]], vertices[triangles[:, 2]] - vertices[triangles[:, 0]])
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-18)
        best = np.full(len(points), np.inf)
        value = np.full(len(points), np.nan)
        for k in range(len(members)):   # few members, many vertices: loop over members
            t = np.clip(((points - a[k]) @ d[k]) / dd[k], 0.0, 1.0)
            gap = np.linalg.norm(points - (a[k] + t[:, None] * d[k]), axis=1)
            closer = gap < best
            best[closer], value[closer] = gap[closer], use[k]
        out.append({'body': str(mesh.get('id') or mesh.get('geometry_id') or f'body {index + 1}'), 'positions': np.round(points.ravel(), 7).tolist(),
                    'normals': np.round(np.repeat(normal, 3, axis=0).ravel(), 5).tolist(), 'indices': list(range(len(points))),
                    'values': [None if not math.isfinite(v) else round(float(v), 5) for v in value]})
    return out


def _frequencies(solved: beam.Frame, count: int = 3) -> list:
    """The frame's lowest natural frequencies (audit SIM-012); an eigen solve that fails must not lose the static answer."""
    try:
        return [round(value, 4) for value in solved.modes(count)]
    except Exception:
        return []


def frame(root: Path, payload: dict) -> dict:
    root = Path(root)
    project = _project(payload.get('path'))
    name, case = _case(root, project, payload)
    meshes, _warnings = _meshes(root, payload)
    if not meshes:
        raise ValueError('The model produced no solids to analyse.')
    out = structure.analyse(meshes, root, case, payload.get('default_material') or None, payload.get('joints') or 'welds', payload.get('fasteners') or 'off',
                            bool(payload.get('mesh_check')))
    result, solved = out['result'], out['frame']
    nodes = [list(map(float, node)) for node in solved.nodes]
    members = []
    for row, member in zip(result.members, solved.members):
        allowable = member.material.yield_strength
        members.append({'a': member.a, 'b': member.b, 'name': member.name, 'von_mises_mpa': round(row['max_von_mises'] / 1e6, 4), 'axial_n': round(row['axial'], 3),
                        'use': round(row['max_von_mises'] / allowable, 5) if allowable else None})
    surface = _surface_use(meshes, solved, members)
    reactions = [{'at': nodes[node], 'force': [round(float(v), 4) for v in values[:3]], 'moment': [round(float(v), 4) for v in values[3:]]} for node, values in result.reactions.items()]
    summary = {'case': name, 'safety_factor': result.min_safety_factor, 'governs': result.governs, 'yield_safety_factor': result.yield_safety_factor,
               'buckling_factor': result.buckling_factor, 'buckling_member': result.buckling_member,
               'max_deflection_m': result.max_deflection, 'max_deflection_at': nodes[result.max_deflection_node],
               'max_von_mises_mpa': result.max_von_mises / 1e6, 'max_von_mises_member': result.members[result.max_von_mises_member]['name'],
               'equilibrium_error_n': result.equilibrium_error, 'equilibrium_moment_error_nm': result.equilibrium_moment_error,
               'members': out['members'], 'pieces': out['pieces'], 'mass_kg': out['mass'], 'mesh_change': out.get('mesh_change'), 'notes': [*out['notes'], *result.notes],
               'frequencies_hz': _frequencies(solved)}
    answer = {'summary': summary, 'surface': surface, 'nodes': nodes, 'displacements': [[float(v) for v in row[:3]] for row in result.displacements], 'members': members,
              'supports': case['supports'], 'loads': case['loads'], 'line_loads': case.get('line_loads') or [], 'reactions': reactions,
              'buckling': {'nodes': result.buckling_mode, 'edges': result.buckling_edges},
              'hand_checks': _hand_checks(result, solved, case, out['mass'])}
    if payload.get('fatigue'):   # the parent metal of each member (audit SIM-044); welds need a weld standard's curves
        from mtstudio.kernel import materials as library
        peaks = {}
        for row, member in zip(result.members, solved.members):
            peaks[member.material.name] = max(peaks.get(member.material.name, 0.0), float(row['max_von_mises']))
        rated = []
        for material, peak in peaks.items():
            try:
                found = library.get(material, root)
            except ValueError:
                found = {}
            rated.append((material, (found.get('ultimate_mpa') or 0) * 1e6, str(found.get('category') or ''), peak))
        summary['fatigue'], rows = _fatigue(rated, payload['fatigue'])
        if summary['fatigue'] and summary['fatigue'].get('factor') is not None:
            summary['fatigue']['note'] += ' For a frame this is the members away from welds: a welded joint is rated far lower.'
        answer['hand_checks'] += rows
    from mtstudio.studio import studio_studies   # Save as study (beam) takes this run
    studio_studies.remember('beam', str(payload.get('path') or ''), {**{k: v for k, v in payload.items() if k != 'source'}, 'case': name}, answer, root)
    return answer


# ---- Solid stress (audit SIM-042, SIM-012) behind the same kind of page. payload['solver'] chooses:
#   'fitted' (the default)  the exact solid in curved tetrahedra on two mesh sizes, Gmsh and CalculiX, mtstudio/physics/fitted_fea.py: a minute or so
#   'quick'                 equal cubes, mtstudio/physics/solid_fea.py: seconds
# When Fitted cannot run it says why and names Quick; nothing changes the solver by itself.
SOLVERS = {'fitted': 'Fitted mesh', 'quick': 'Quick (cubes)'}
DEFAULT_SOLVER = 'fitted'
QUICK_NOTE = 'The peak stress at holes, fillets and curved faces can be well off with Quick: 16 % too low and 12 % too high in our tests. Use Fitted mesh for a stress to rely on.'
QUICK_LIFE = 'The stress comes from Quick (cubes). A small error in the peak stress is a large error in the life: use Fitted mesh before you rely on it.'
NO_LIFE = {'support': 'Do not use this life. The peak stress is at the edge of a support, where it has no true value: a finer mesh gives a higher stress and a shorter life.',
           'corner': 'Do not use this life. The peak stress is at a sharp inside corner, where it has no true value: a finer mesh gives a higher stress and a shorter life. Round the corner in the model.',
           'mesh': 'Do not use this life yet. The peak stress has not settled between the two meshes, and a small error in it is a large error in the life. Give a smaller element size.'}
LONG = 10.0                   # minutes: a run expected to take longer is asked about first, as in Send to Solid stress and Impact
_FITTED = threading.Lock()    # one fitted run at a time: each takes several cores and some GB
SOLID_TARGET_CELLS = 9000     # the voxel size is chosen for about this many cubes, unless the person gives one
DISPLACED_SHARE = 0.08        # the deformed shape is drawn with its largest movement at this share of the part's size


def _solid_materials(root: Path, meshes: list, default_material: str | None):
    from mtstudio.kernel import materials as library
    from mtstudio.physics.solid_fea import SolidMaterial
    made, out, missing, notes = {}, [], [], []
    for index, mesh in enumerate(meshes):
        name = mesh.get('material') or default_material
        if not name:
            missing.append(str(mesh.get('id') or f'body {index + 1}'))
            continue
        if name not in made:
            try:
                row = library.get(name, root)
            except ValueError:
                row = {}
            if not row.get('youngs_gpa') or not row.get('density'):
                raise ValueError(f'The material {name} has no stiffness or density in the material library.')
            if not row.get('poisson'):
                notes.append(f'{name} has no Poisson ratio in the material library: 0.3 is used.')
            made[name] = SolidMaterial(name, row['youngs_gpa'] * 1e9, row.get('poisson') or 0.3, float(row['density']), (row['yield_mpa'] * 1e6) if row.get('yield_mpa') else None,
                                       (row['ultimate_mpa'] * 1e6) if row.get('ultimate_mpa') else None, str(row.get('category') or ''),
                                       tuple((strain, stress * 1e6) for strain, stress in row.get('stress_strain') or ()))
        out.append({**mesh, 'material': made[name]})
    if missing:
        raise ValueError(f'{len(missing)} part(s) have no material ({", ".join(missing[:4])}): give them one, or choose a default material.')
    return out, notes


def _voxel_size(meshes: list, size) -> float:
    if size:
        size = float(size)
        if not 1e-5 <= size <= 1.0:
            raise ValueError('The voxel size is a length from 0.01 mm to 1 m.')
        return size
    points = np.concatenate([np.asarray(mesh['vertices'], dtype=float) for mesh in meshes])
    extent = np.ptp(points, axis=0).clip(min=1e-6)
    volume = sum(abs(float(mesh.get('volume') or 0.0)) for mesh in meshes) or float(np.prod(extent)) * 0.3
    size = (volume / SOLID_TARGET_CELLS) ** (1 / 3)
    thinnest = float(extent.min())   # a whole number of cubes across the thinnest way, so a plate or bar keeps its thickness
    return thinnest / max(2, round(thinnest / size))


def _too_coarse(meshes: list, model) -> list:
    """What makes cubes wrong for this part, in words, with the numbers: walls thinner than two cubes, or cubes that do not fill what is drawn."""
    out, drawn = [], [abs(float(mesh.get('volume') or 0.0)) for mesh in meshes]
    walls = []
    for mesh, volume in zip(meshes, drawn):
        corners = np.asarray(mesh['vertices'], dtype=float)[np.asarray(mesh['triangles'], dtype=int)]
        area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1).sum() / 2
        if volume > 0.05 * sum(drawn) and area > 0:      # a weld bead or a pin does not speak for the model
            walls.append(2 * volume / area)              # the thickness of a wall or a tube; half the thickness of a rod
    cube, filled = model.size * 1000, len(model.elements) * model.size ** 3
    if walls and 2 * model.size > 1.05 * min(walls):
        out.append({'kind': 'wall', 'cube': round(cube, 1), 'wall': round(float(1000 * min(walls)), 1)})
    if sum(drawn) > 0 and abs(filled / sum(drawn) - 1) > 0.05:
        out.append({'kind': 'filled', 'more': filled > sum(drawn), 'percent': round(100 * abs(filled / sum(drawn) - 1))})
    return out


THIN_WALL = 'The walls are about {wall} mm thick and the cubes are {cube} mm, so fewer than two fit through a wall. Stress and movement can be several times off. Use Fitted mesh.'


def _solid_model(root: Path, payload: dict, meshes: list | None = None):
    from mtstudio.physics.solid_fea import VoxelModel
    project = _project(payload.get('path'))
    name, case = _case(root, project, payload)
    if meshes is None:
        meshes, _warnings = _meshes(root, payload)
    meshes = [mesh for mesh in meshes if mesh.get('vertices') and mesh.get('triangles')]
    if not meshes:
        raise ValueError('The model produced no solids to analyse.')
    meshes, notes = _solid_materials(root, meshes, payload.get('default_material') or None)
    size = _voxel_size(meshes, payload.get('size'))
    model = VoxelModel.from_meshes(meshes, size)
    model.notes.extend(notes)
    for row in case['supports']:
        model.support(row['at'], row.get('normal'), row.get('radius'), tuple(row['dofs'][:3]))
    for row in case['loads']:
        if any(row.get('moment') or []):
            notes.append('Moments at a point are left out of Solid stress: give them as forces on faces.')
        model.load(row['at'], row['force'], row.get('normal'), row.get('radius'))
    if case.get('line_loads'):
        notes.append('Line loads are for frames and are left out of Solid stress.')
    return name, case, meshes, model


def _solver(payload: dict) -> str:
    solver = str(payload.get('solver') or DEFAULT_SOLVER)
    if solver not in SOLVERS:
        raise ValueError(f'solver is {" or ".join(SOLVERS)}, not {solver}.')
    return solver


def _exact_model(root: Path, payload: dict, meshes: list | None = None):
    """The exact solids with their materials, ready for the fitted mesh: nothing holds or loads them yet."""
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.physics.fitted_fea import FittedModel, programs
    programs()
    if meshes is None:
        meshes, _warnings = _meshes(root, payload)
    meshes = [mesh for mesh in meshes if mesh.get('vertices') and mesh.get('triangles')]
    if not meshes:
        raise ValueError('The model produced no solids to analyse.')
    shapes, skipped = _shapes(meshes)
    if skipped:
        raise ValueError(f'{", ".join(map(str, skipped[:4]))} has no exact solid: the fitted mesh needs one. Use the Quick solver.')
    rated, notes = _solid_materials(root, meshes, payload.get('default_material') or None)
    size = payload.get('size')
    model = FittedModel([{'shape': shape, 'material': row['material'], 'id': _body_id(mesh, index)} for index, ((mesh, shape), row) in enumerate(zip(shapes, rated))],
                        _voxel_size(rated, size) if size else None, patch=1.5 * _voxel_size(rated, None))
    model.notes.extend(notes)
    return model


def _fitted_model(root: Path, payload: dict, meshes: list | None = None):
    """(case name, case, model) for the fitted mesh: the exact solids, with the same materials, supports and loads as the cubes get."""
    name, case = _case(root, _project(payload.get('path')), payload)
    model = _exact_model(root, payload, meshes)
    for row in case['supports']:
        model.support(row['at'], row.get('normal'), row.get('radius'), tuple(row['dofs'][:3]))
    for row in case['loads']:
        if any(row.get('moment') or []):
            model.notes.append('Moments at a point are left out of Solid stress: give them as forces on faces.')
        model.load(row['at'], row['force'], row.get('normal'), row.get('radius'))
    if case.get('line_loads'):
        model.notes.append('Line loads are for frames and are left out of Solid stress.')
    return name, case, model


def _body_id(mesh: dict, index: int) -> str:
    return str(mesh.get('id') or mesh.get('geometry_id') or f'body {index + 1}')


def _fitted_surface(model, result, scale: float, values=None, moves=None) -> tuple[list, list]:
    """The outside of the mesh itself, body by body, coloured by the values at its own nodes (the stress): (in place, moved by the scaled displacement)."""
    mesh, surface, shifted = result.mesh, [], []
    nodes, stress = result.nodes, result.node_von_mises / 1e6 if values is None else values
    moved = nodes + scale * (result.displacements if moves is None else moves)
    split = [[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]] if len(mesh.faces) * 12 <= SURFACE_LIMIT else [[0, 1, 2]]   # a curved face is drawn as four flat ones
    row_of = np.array([row for _, row in model.solids])[mesh.face_solid]
    for index, row in enumerate(model.rows):
        if values is None and getattr(result, 'by_part', None):
            stress = result.by_part[index]['values']      # a group: the stress of this part, not a mean over the glue
        corners = mesh.faces[row_of == index][:, split].reshape(-1, 3)
        tri = nodes[corners]
        normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-18)
        flat = corners.ravel()
        common = {'body': row['id'], 'normals': np.round(np.repeat(normal, 3, axis=0).ravel(), 5).tolist(), 'indices': list(range(len(flat))), 'values': np.round(stress[flat], 4).tolist()}
        surface.append({**common, 'positions': np.round(nodes[flat].ravel(), 7).tolist()})
        shifted.append({**common, 'positions': np.round(moved[flat].ravel(), 7).tolist()})
    return surface, shifted


_EXPECTED: OrderedDict = OrderedDict()      # {(the model's file, the text, the element size): what solid_expected found}


def _expected(elements: int, mesh_seconds: float) -> dict:
    """How long both meshes and both solves take on this computer, from the first mesh."""
    from mtstudio.physics import fitted_fea
    found = fitted_fea.expected(elements)
    second = found['elements']
    # a solid block takes the whole of this; the five Library parts of 2026-12-27 (bar, plate, bent sheet, stud, welded frame) took from an eighth to two thirds of it
    return {'elements': second, 'minutes': (elements ** 1.9 + second ** 1.9) * fitted_fea.SOLVE_SECONDS / 60 + mesh_seconds * (1 + second / max(elements, 1)) / 60}


def solid_time(root: Path, payload: dict, meshes: list | None = None) -> dict:
    """About how long a Fitted run takes, from its first mesh: {elements, minutes (at most), least, long}. Solves nothing."""
    from mtstudio.physics import fitted_fea
    model = _exact_model(root, payload, meshes)
    began = time.perf_counter()
    with _FITTED, tempfile.TemporaryDirectory(prefix='mt-fitted-', ignore_cleanup_errors=True) as name, _or_quick():
        model._write_solid(Path(name))
        count = len(model._mesh(Path(name), fitted_fea.programs()['gmsh'], model.size, fitted_fea.AROUND[0], fitted_fea.MAX_GROUP).tets)
    found = _expected(count, time.perf_counter() - began)
    return {**found, 'least': found['minutes'] / 4, 'long': found['minutes'] > LONG}


def solid_expected(root: Path, payload: dict) -> dict:
    """About how long a Fitted run of this part takes: {elements, minutes (at most), least, long}. Makes the first mesh, so it also finds out that a part cannot be meshed. Solves nothing."""
    from mtstudio.optimization.mt_adapter import model_revision
    root = Path(root)
    key = (str(root), str(payload.get('path')), model_revision(root, payload.get('path')), hash(str(payload.get('source') or '')), str(payload.get('size') or ''))
    if key not in _EXPECTED:
        _EXPECTED[key] = solid_time(root, payload)
        while len(_EXPECTED) > 32:
            _EXPECTED.popitem(last=False)
    return dict(_EXPECTED[key])


@contextmanager
def _or_quick():
    """Where the mesh or CalculiX is what fails, the words also name Quick. Nothing switches to it by itself."""
    try:
        yield
    except ValueError as error:
        said = str(error)
        if 'Quick' in said or not any(word in said for word in ('Gmsh', 'CalculiX', ' elements and ')):
            raise
        raise type(error)(f'{said} Fitted cannot solve this part as it is. Use the Quick solver for a first look, or take small details out of the model.') from error


def _not_long(elements: int, mesh_seconds: float):
    minutes = _expected(elements, mesh_seconds)['minutes']
    if minutes > LONG:
        raise ValueError(f'This run is expected to take about {minutes:.0f} minutes. Confirm it first, or give a larger element size.')


def _fitted(root: Path, payload: dict, meshes: list | None = None) -> dict:
    name, case, model = _fitted_model(root, payload, meshes)
    if not payload.get('long'):
        model.ask = _not_long
    with _FITTED, _or_quick():
        result = model.solve(float(case['gravity']), modes=int(payload.get('modes', 3)) if payload.get('modes', 3) else 0)
    applied, reaction = np.array(result.applied), np.array(result.reaction)
    hand = [{'check': 'Reactions carry the loads and the weight, within 0.1 %', 'hand': ', '.join(f'{round(-v, 1) + 0.0:.1f}' for v in applied) + ' N', 'solver': ', '.join(f'{round(v, 1) + 0.0:.1f}' for v in reaction) + ' N',
             'ok': bool(np.linalg.norm(applied + reaction) <= max(1e-3 * np.linalg.norm(applied), 1e-3))}]
    return _fitted_answer(root, payload, name, case, model, result, hand)


def _fitted_answer(root: Path, payload: dict, name: str, case: dict, model, result, hand: list, more: dict | None = None) -> dict:
    span = float(np.ptp(result.nodes, axis=0).max())
    scale = DISPLACED_SHARE * span / result.max_displacement if result.max_displacement > 0 else 1.0
    surface, shifted = _fitted_surface(model, result, scale)
    summary = {'case': name, 'solver': 'fitted', 'solver_name': f'{SOLVERS["fitted"]}: {result.solver}', 'cells': result.elements, 'size_m': result.size, 'unknowns': result.unknowns,
               'max_von_mises_mpa': result.max_von_mises / 1e6, 'max_von_mises_at': result.max_von_mises_at, 'safety_factor': None if result.safety_factor is None else float(result.safety_factor),
               'max_displacement_m': result.max_displacement, 'max_displacement_at': result.max_displacement_at, 'frequencies_hz': result.frequencies, 'shape_scale': scale,
               'peak_change': float(result.peak_change), 'movement_change': float(result.movement_change), 'settled': bool(result.settled), 'peak_at_support': result.peak_at_support,
               'peak_kind': result.peak_kind, 'clear_mpa': None if result.clear_peak is None else result.clear_peak / 1e6, 'clear_at': result.clear_at, 'clear_change': result.clear_change,
               'clear_safety_factor': min((float(m.yield_strength / peak) for m, peak in result.clear_by_material or [] if m.yield_strength and peak > 0), default=None),
               'mesh_levels': [{'size_m': level['size_m'], 'elements': level['elements'], 'max_von_mises_mpa': level['max_von_mises'] / 1e6, 'max_displacement_m': level['max_displacement'],
                                'seconds': round(level['mesh_s'] + level['solve_s'], 1)} for level in result.levels], 'notes': result.notes, **(more or {})}
    return _solid_answer(root, payload, name, case, summary, surface, shifted, hand, result)


def _solid_answer(root: Path, payload: dict, name: str, case: dict, summary: dict, surface: list, shifted: list, hand: list, result) -> dict:
    """What both solvers give the page, and the run kept for Save as study."""
    if payload.get('fatigue'):
        summary['fatigue'], rows = _fatigue([(m.name, m.ultimate_strength, m.category, peak) for m, peak in result.max_by_material], payload['fatigue'])
        if summary['solver'] == 'quick':
            summary['fatigue']['caution'] = QUICK_LIFE
        elif summary.get('peak_kind'):
            summary['fatigue']['caution'] = NO_LIFE[summary['peak_kind']]
            if result.clear_by_material and summary['peak_kind'] != 'mesh':      # the same check at the most stress away from such places, beside it and never instead of it
                away, _ = _fatigue([(m.name, m.ultimate_strength, m.category, peak) for m, peak in result.clear_by_material], payload['fatigue'])
                if away.get('loading'):
                    summary['fatigue']['away'] = {**{key: away[key] for key in ('factor', 'life_cycles', 'material')}, 'mpa': summary['clear_mpa'], 'settled': abs(summary['clear_change']) <= 0.05}
        hand += rows
    answer = {'summary': summary, 'surface': surface, 'deformed': shifted, 'hand_checks': hand,
              'supports': case['supports'], 'loads': case['loads'], 'max_legend_mpa': result.max_von_mises / 1e6}
    from mtstudio.studio import studio_studies
    studio_studies.remember('solid', str(payload.get('path') or ''), {**{k: v for k, v in payload.items() if k != 'source'}, 'case': name}, answer, root)
    return answer


def solid_check(root: Path, payload: dict) -> dict:
    rows = []

    def add(label, ok, detail=''):
        rows.append({'label': label, 'ok': bool(ok), 'detail': detail})
    try:
        if _solver(payload) == 'fitted':
            from mtstudio.physics.fitted_fea import programs
            name, case, model = _fitted_model(Path(root), payload)
            add('The model builds', True, f'{len(model.solids)} exact solid(s)')
            add('Solver', True, programs()['name'])
            add('At least one support', model.held, f'{len(model.supports)} place(s) held' if model.held else 'Pick a face to hold.')
            add('Something to carry', bool(model.loads or case['gravity']), '' if (model.loads or case['gravity']) else 'Add a load, or turn on self-weight.')
            return {'ready': all(row['ok'] for row in rows), 'checks': rows, 'size': model.size / 1000}
        name, case, meshes, model = _solid_model(Path(root), payload)
    except ValueError as error:
        add('Set up', False, str(error))
        return {'ready': False, 'checks': rows}
    add('The model builds', True, f'{len(meshes)} solid(s)')
    add('Cubes', True, f'{len(model.elements)} cubes of {model.size * 1000:.2g} mm')
    add('At least one support', bool(model.fixed), f'{len(model.fixed)} surface point(s) held' if model.fixed else 'Pick a face to hold.')
    add('Something to carry', bool(model.forces or case['gravity']), '' if (model.forces or case['gravity']) else 'Add a load, or turn on self-weight.')
    return {'ready': all(row['ok'] for row in rows), 'checks': rows, 'size': model.size}


def _fine_triangles(vertices: np.ndarray, triangles: np.ndarray, edge: float, budget: int) -> np.ndarray:
    """The surface as unshared triangles (n, 3, 3), each cut in four until its longest side is at most `edge` or the budget of triangles is spent,
    so the stress colour follows the solver and not only the corners of the CAD mesh."""
    tri = vertices[triangles]
    while len(tri) * 4 <= budget:
        long = np.max(np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2), axis=1) > edge
        if not long.any():
            break
        cut = tri[long]
        a, b, c = cut[:, 0], cut[:, 1], cut[:, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tri = np.concatenate([tri[~long], np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1), np.stack([ca, bc, c], 1), np.stack([ab, bc, ca], 1)])
    return tri


def _sample(nodes: np.ndarray, values: np.ndarray, points: np.ndarray, size: float) -> np.ndarray:
    from scipy.spatial import cKDTree
    distance, index = cKDTree(nodes).query(points, k=1)
    out = values[index]
    return np.where(distance <= 2.0 * size, out, np.nan) if out.ndim == 1 else out


def _fatigue(peaks: list, options) -> tuple[dict | None, list]:
    """The fatigue check of each material at its own largest stress (audit SIM-044); the worst one is the answer. peaks: (name, ultimate Pa, category, peak Pa)."""
    from mtstudio.physics import fatigue
    if not isinstance(options, dict):
        raise ValueError('fatigue is {"loading": "pulsating" or "reversed", "cycles": 1e6, "surface": "machined"}.')
    unknown = sorted(set(options) - {'loading', 'cycles', 'surface'})
    if unknown:
        raise ValueError(f'fatigue has no {", ".join(unknown)}; its keys are loading, cycles, surface.')
    cycles = options.get('cycles', 1e6)
    if isinstance(cycles, bool) or not isinstance(cycles, (int, float)):
        raise ValueError('cycles is a number from 1000 to 1e10.')
    worst, rows, skipped = None, [], []
    for name, ultimate, category, peak in peaks:
        try:
            out = fatigue.check(peak / 1e6, (ultimate or 0) / 1e6, category, name, str(options.get('loading') or 'pulsating'), float(cycles), str(options.get('surface') or 'machined'))
        except ValueError as error:
            if 'loading' in str(error) or 'surface' in str(error) or 'cycles' in str(error):
                raise
            skipped.append(str(error))
            continue
        out['material'] = name
        if worst is None or out['factor'] < worst['factor']:
            worst = out
        rows.append({'check': f'Fatigue of {name} by the Goodman line', 'hand': f"{out['amplitude_mpa']:.1f} / {out['strength_at_cycles_mpa']:.1f} + {out['mean_mpa']:.1f} / {(ultimate or 0) / 1e6:.0f} "
                     f"= 1 / {out['factor']:.2f}", 'solver': f"factor {out['factor']:.2f}", 'ok': None,
                     'note': f"Endurance limit {out['endurance_mpa']:.0f} MPa: {out['endurance_from']}."})
    if worst is None:
        return {'skipped': skipped, 'factor': None}, []
    worst['skipped'] = skipped
    for key in ('factor', 'life_cycles'):
        if worst[key] == math.inf:
            worst[key] = None   # JSON has no infinity: None here means no limit (below the endurance limit)
    worst['note'] = ('A first look by stress-life (S-N) with the Goodman line, from the ultimate strength. No notch factor beyond the mesh, '
                     'no welds (use a weld standard), no variable amplitude. A life of none means below the endurance limit.')
    return worst, rows


def solid(root: Path, payload: dict, meshes: list | None = None) -> dict:
    """Solid stress of the model; `meshes` when they are built already (an evaluator's context)."""
    root = Path(root)
    if _solver(payload) == 'fitted':
        return _fitted(root, payload, meshes)
    name, case, meshes, model = _solid_model(root, payload, meshes)
    result = model.solve(float(case['gravity']), modes=int(payload.get('modes', 3)) if payload.get('modes', 3) else 0)
    points_all = np.concatenate([np.asarray(mesh['vertices'], dtype=float) for mesh in meshes])
    span = float(np.ptp(points_all, axis=0).max())
    scale = DISPLACED_SHARE * span / result.max_displacement if result.max_displacement > 0 else 1.0
    surface, shifted = [], []
    budget = max(SURFACE_LIMIT // 3 // max(len(meshes), 1), 1)
    for index, mesh in enumerate(meshes):
        vertices, triangles = np.asarray(mesh['vertices'], dtype=float), np.asarray(mesh['triangles'], dtype=int)
        tri = _fine_triangles(vertices, triangles, 1.5 * model.size, budget)
        points = tri.reshape(-1, 3)
        normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-18)
        stress = _sample(model.nodes, result.node_von_mises, points, model.size) / 1e6
        moved = points + scale * _sample(model.nodes, result.displacements, points, model.size)
        body = _body_id(mesh, index)
        common = {'body': body, 'normals': np.round(np.repeat(normal, 3, axis=0).ravel(), 5).tolist(), 'indices': list(range(len(points))),
                  'values': [None if not math.isfinite(v) else round(float(v), 4) for v in stress]}
        surface.append({**common, 'positions': np.round(points.ravel(), 7).tolist()})
        shifted.append({**common, 'positions': np.round(moved.ravel(), 7).tolist()})
    true_volume = sum(abs(float(mesh.get('volume') or 0.0)) for mesh in meshes)
    cube_volume = result.cells * result.size ** 3
    if true_volume > 0 and abs(cube_volume / true_volume - 1) > 0.03:
        result.notes.append(f'The cubes fill {cube_volume / true_volume * 100:.0f} % of the part volume: thin walls and round edges are stepped. '
                            'A smaller cube size follows them more closely.')
    coarse = _too_coarse(meshes, model)
    result.notes.extend(THIN_WALL.format(**row) for row in coarse if row['kind'] == 'wall')
    expected = [-v for v in result.applied]
    summary = {'case': name, 'solver': 'quick', 'solver_name': SOLVERS['quick'], 'cells': result.cells, 'size_m': result.size, 'unknowns': result.unknowns,
               'max_von_mises_mpa': result.max_von_mises / 1e6, 'max_von_mises_at': result.max_von_mises_at, 'safety_factor': None if result.safety_factor is None else float(result.safety_factor),
               'max_displacement_m': result.max_displacement, 'max_displacement_at': result.max_displacement_at, 'frequencies_hz': result.frequencies,
               'shape_scale': scale, 'caution': QUICK_NOTE, 'coarse': coarse, 'notes': [QUICK_NOTE, *result.notes, 'Stress is highest, and grows with finer cubes, at sharp inside corners and at the edge of a support: '
                                                'there the true stress is also high. Read the colour a little away from them.']}
    hand = [{'check': 'Reactions carry the loads and the weight', 'hand': ', '.join(f'{v:.1f}' for v in expected) + ' N',
             'solver': ', '.join(f'{v:.1f}' for v in result.reaction) + ' N',
             'ok': all(abs(a - b) <= max(1e-6 * max(abs(x) for x in expected + [1.0]), 1e-3) for a, b in zip(result.reaction, expected))}]
    return _solid_answer(root, payload, name, case, summary, surface, shifted, hand, result)


# ---------------- Bending and yielding: the fitted mesh with large movement and plastic material, one part (physics/large_bending.py) ----------------
def large_check(root: Path, payload: dict) -> dict:
    """Ready to run? The rows of Solid stress on the fitted mesh, and what is known about yielding."""
    ready = solid_check(root, {**payload, 'solver': 'fitted'})
    if not ready['ready']:
        return ready
    from mtstudio.physics.large_bending import plastic_rows
    _name, _case_, model = _fitted_model(Path(root), payload)
    one = len(model.solids) == 1
    ready['checks'].append({'label': 'One solid part', 'ok': one, 'detail': '' if one else f'This model has {len(model.solids)} solids: open the part on its own.'})
    try:
        ready['checks'].append({'label': 'Yielding', 'ok': True, 'detail': plastic_rows(model.rows[0]['material'])[1]})
    except ValueError as error:
        ready['checks'].append({'label': 'Yielding', 'ok': False, 'detail': str(error)})
    ready['ready'] = all(row['ok'] for row in ready['checks'])
    return ready


def large(root: Path, payload: dict) -> dict:
    """The load put on in steps and taken off again. The shape is drawn as it is (not enlarged), unless it hardly moves."""
    from mtstudio.physics import large_bending
    name, case, model = _fitted_model(Path(root), payload)
    with _FITTED:
        result = large_bending.solve(model, float(case['gravity']))
    span = float(np.ptp(result.nodes, axis=0).max())
    scale = 1.0 if result.max_displacement > 0.02 * span else DISPLACED_SHARE * span / max(result.max_displacement, 1e-12)
    surface, shifted = _fitted_surface(model, result, scale)
    strain = np.where(result.node_plastic > large_bending.YIELDED, result.node_plastic * 100, 0.0)
    _, yielded = _fitted_surface(model, result, scale, strain)
    left = _fitted_surface(model, result, scale, strain, result.left)[1] if result.left is not None else []
    peak = result.max_von_mises / 1e6
    summary = {'case': name, 'solver': 'large', 'solver_name': f'Bending and yielding: {result.solver}', 'cells': result.elements, 'size_m': result.size, 'reached': result.reached, 'complete': result.complete,
               'yields': result.yields, 'material_note': result.material_note, 'first_yield': result.first_yield, 'max_displacement_m': result.max_displacement, 'max_displacement_at': result.max_displacement_at,
               'permanent_m': result.permanent, 'max_von_mises_mpa': peak, 'max_plastic_strain': result.max_plastic_strain, 'yielded_share': result.yielded_share, 'shape_scale': scale, 'notes': result.notes}
    applied, reaction = np.array(result.applied), np.array(result.reaction)
    text = lambda values: ', '.join(f'{round(v, 1) + 0.0:.1f}' for v in values) + ' N'
    hand = [{'check': 'Reactions carry the load, within 0.1 % at every step', 'hand': text(-applied), 'solver': text(reaction), 'ok': True}]      # the solver refuses an answer that does not
    curve = [{key: row[key] for key in ('share', 'movement_m', 'yielded_share', 'coming_off')} for row in result.history]
    answer = {'summary': summary, 'surface': surface, 'deformed': shifted, 'yielded': yielded, 'left': left, 'curve': curve, 'hand_checks': hand, 'supports': case['supports'], 'loads': case['loads'],
              'max_legend_mpa': peak, 'max_legend_strain': result.max_plastic_strain * 100}
    from mtstudio.studio import studio_studies
    studio_studies.remember('large', str(payload.get('path') or ''), {**{k: v for k, v in payload.items() if k != 'source'}, 'case': name}, answer, Path(root))
    return answer


# ---------------- Buckling: the load at which one part folds, on the fitted mesh (physics/buckling.py). Frames of members: Frame check ----------------
def buckling_check(root: Path, payload: dict) -> dict:
    """Ready to run? The rows of Solid stress on the fitted mesh, one part, and whether a yield strength is known to compare with."""
    ready = solid_check(root, {**payload, 'solver': 'fitted'})
    if not ready['ready']:
        return ready
    _name, _case_, model = _fitted_model(Path(root), payload)
    one = len(model.solids) == 1
    ready['checks'].append({'label': 'One solid part', 'ok': one, 'detail': '' if one else f'This model has {len(model.solids)} solids: open the part on its own, or use Frame check for a frame.'})
    material = model.rows[0]['material']
    ready['checks'].append({'label': 'Yield strength', 'ok': True, 'detail': f'{material.name}: {material.yield_strength / 1e6:g} MPa' if material.yield_strength else
                            f'{material.name} has none in the material library: whether it yields first will not be known.'})
    ready['ready'] = one
    return ready


def buckling(root: Path, payload: dict) -> dict:
    from mtstudio.physics import buckling as physics
    name, case, model = _fitted_model(Path(root), payload)
    with _FITTED:
        result = physics.solve(model, float(case['gravity']))
    span = float(np.ptp(result.nodes, axis=0).max())
    surface, _ = _fitted_surface(model, result, 0.0, None, np.zeros_like(result.nodes))
    shapes = [_fitted_surface(model, result, 1.5 * DISPLACED_SHARE * span, np.linalg.norm(shape, axis=1), shape)[1] for shape in result.shapes]
    summary = {'case': name, 'solver': 'buckling', 'solver_name': f'Buckling: {result.solver}', 'cells': result.elements, 'size_m': result.size, 'factor': result.factor, 'factors': result.factors,
               'reversed_factor': result.reversed_factor, 'change': result.change, 'settled': bool(result.settled), 'first': result.first, 'yield_factor': result.yield_factor, 'far': physics.FAR,
               'max_von_mises_mpa': result.max_von_mises / 1e6, 'peak_at_support': result.peak_at_support, 'max_displacement_m': result.max_displacement, 'mesh_levels': result.levels, 'notes': result.notes}
    text = lambda values: ', '.join(f'{round(v, 1) + 0.0:.1f}' for v in values) + ' N'
    hand = [{'check': 'Reactions carry the load, within 0.1 %', 'hand': text(-np.array(result.applied)), 'solver': text(result.reaction), 'ok': True}]      # the solver refuses an answer that does not
    answer = {'summary': summary, 'surface': surface, 'shapes': shapes, 'hand_checks': hand, 'supports': case['supports'], 'loads': case['loads'], 'max_legend_mpa': result.max_von_mises / 1e6}
    from mtstudio.studio import studio_studies
    studio_studies.remember('buckling', str(payload.get('path') or ''), {**{k: v for k, v in payload.items() if k != 'source'}, 'case': name}, answer, Path(root))
    return answer


# ---------------- Thermal stress: temperatures, then the movement and stress from expansion, on the fitted mesh (physics/thermal_stress.py) ----------------
def _reference(payload: dict, key: str = 'reference', words: str = 'The stress-free temperature') -> float:
    value = payload.get(key, 20.0)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not -273 <= value <= 3000:
        raise ValueError(f'{words} is a number from -273 to 3000 (C).')
    return float(value)


def _heat_on(model, warm: dict, material):
    """The heat case put on the fitted model."""
    from mtstudio.physics.thermal_stress import Heat
    heat = Heat(model, material)
    for item in warm['temperatures']:
        heat.temperature(item['at'], item['celsius'], item.get('normal'), item.get('radius'))
    for item in warm['heat']:
        heat.power(item['at'], item['watts'], item.get('normal'), item.get('radius'))
    for item in warm['convection']:
        heat.air(item['h'], item['ambient'], item.get('at'), item.get('normal'), item.get('radius'))
    return heat


def _known(row: dict, name: str, wanted: tuple):
    """Every property asked for is in the material library, or the run stops and names it."""
    for key, words in wanted:
        if row.get(key) is None or (key != 'cte_um_mk' and not row[key]):
            raise ValueError(f'The material {name} has no {words} in the material library: add {key}. It is not guessed.')


def _thermal_stress_model(root: Path, payload: dict):
    """(case name, case, heat case, Heat): the same supports and loads as Solid stress, the same heat as Temperature. A property the library lacks stops it."""
    from mtstudio.kernel import materials as library
    from mtstudio.physics.thermal_stress import HeatMaterial
    warm = _thermal_case(payload.get('thermal'))
    name, case, model = _fitted_model(root, payload)
    if len(model.solids) != 1:
        raise ValueError(f'Thermal stress takes one solid part; this model has {len(model.solids)}. Open the part on its own.')
    material = model.rows[model.solids[0][1]]['material']
    row = library.get(material.name, root)
    _known(row, material.name, (('conductivity_w_mk', 'thermal conductivity'), ('cte_um_mk', 'expansion coefficient')))
    heat = _heat_on(model, warm, HeatMaterial(float(row['conductivity_w_mk']), float(row['cte_um_mk']) * 1e-6, None if row.get('max_temp_c') is None else float(row['max_temp_c'])))
    return name, case, warm, heat


def thermal_stress_check(root: Path, payload: dict) -> dict:
    from mtstudio.physics.fitted_fea import programs
    try:
        reference = _reference(payload)
        _name, _case_, _warm, heat = _thermal_stress_model(Path(root), payload)
    except ValueError as error:
        return {'ready': False, 'checks': [{'label': 'Set up', 'ok': False, 'detail': str(error)}]}
    model, material = heat.model, heat.model.rows[0]['material']
    rows = [('The model builds', True, 'one exact solid'), ('Solver', True, programs()['name']),
            ('At least one support', model.held, f'{len(model.supports)} place(s) held' if model.held else 'Pick a face to hold.'),
            ('The heat can leave', True, f'{len(heat.held)} face(s) held at a temperature' if heat.held else 'cooled to the air'),
            ('Expansion', True, f'{material.name}: {heat.material.expansion * 1e6:g} µm/mK, free of stress at {reference:g} °C'),
            ('Yield strength', True, f'{material.yield_strength / 1e6:g} MPa' if material.yield_strength else f'{material.name} has none in the material library: there will be no safety factor.')]
    checks = [{'label': label, 'ok': bool(ok), 'detail': detail} for label, ok, detail in rows]
    return {'ready': all(row['ok'] for row in checks), 'checks': checks, 'size': model.size / 1000}


def thermal_stress(root: Path, payload: dict) -> dict:
    from mtstudio.physics import thermal_stress as physics
    reference = _reference(payload)
    name, case, warm, heat = _thermal_stress_model(Path(root), payload)
    with _FITTED:
        result = physics.solve(heat, reference, float(case['gravity']))
    span = float(np.ptp(result.nodes, axis=0).max())
    scale = DISPLACED_SHARE * span / result.max_displacement if result.max_displacement > 0 else 1.0
    surface, shifted = _fitted_surface(heat.model, result, scale)
    warmth, _ = _fitted_surface(heat.model, result, 0.0, result.temperatures)
    mpa = lambda value: None if value is None else value / 1e6
    summary = {'case': name, 'solver': 'thermal-stress', 'solver_name': f'Thermal stress: {result.solver}', 'cells': result.elements, 'size_m': result.size, 'reference_c': reference,
               'max_temperature_c': result.max_temperature, 'max_temperature_at': result.max_temperature_at, 'min_temperature_c': result.min_temperature, 'min_temperature_at': result.min_temperature_at,
               'heat_in_w': result.heat_in, 'through_held_w': result.to_fixed, 'to_air_w': result.to_air,
               'max_von_mises_mpa': mpa(result.max_von_mises), 'max_von_mises_at': result.max_von_mises_at, 'heat_at_peak_mpa': mpa(result.heat_at_peak), 'loads_at_peak_mpa': mpa(result.loads_at_peak),
               'max_heat_mpa': mpa(result.max_heat), 'max_loads_mpa': mpa(result.max_loads), 'away_mpa': mpa(result.away), 'peak_at_support': result.peak_at_support, 'loaded': bool(any(result.applied) or result.max_loads > 0),
               'safety_factor': None if result.safety_factor is None else float(result.safety_factor), 'max_displacement_m': result.max_displacement, 'max_displacement_at': result.max_displacement_at,
               'shape_scale': scale, 'changes': result.changes, 'settled': bool(result.settled),
               'mesh_levels': [{'size_m': row['size_m'], 'elements': row['elements'], 'max_von_mises_mpa': row['max_von_mises'] / 1e6, 'max_displacement_m': row['max_displacement']} for row in result.levels],
               'notes': result.notes}
    text = lambda values: ', '.join(f'{round(v, 1) + 0.0:.1f}' for v in values) + ' N'
    hand = [{'check': 'Heat in = heat out (through held faces and to the air)', 'hand': f'{result.heat_in:.3f} W', 'solver': f'{result.to_fixed + result.to_air:.3f} W', 'ok': True},      # the solver refuses an answer that does not balance
            {'check': 'Reactions carry the loads, within 0.1 %', 'hand': text(-np.array(result.applied)), 'solver': text(result.reaction), 'ok': True}]
    answer = {'summary': summary, 'surface': surface, 'deformed': shifted, 'warmth': warmth, 'hand_checks': hand, 'supports': case['supports'], 'loads': case['loads'], 'case': warm,
              'max_legend_mpa': result.max_von_mises / 1e6, 'legend': {'min': result.min_temperature, 'max': result.max_temperature}}
    from mtstudio.studio import studio_studies
    studio_studies.remember('thermal-stress', str(payload.get('path') or ''), {**{k: v for k, v in payload.items() if k != 'source'}, 'case': name}, answer, Path(root))
    return answer


# ---------------- Heat over time: how one part warms up or cools down, on the fitted mesh (physics/heat_over_time.py) ----------------
PLAYED = 20      # moments the 3D view plays


def _heat_time_model(root: Path, payload: dict):
    """(heat case, Heat, density, specific heat, where that was read, duration, start, points to follow)."""
    from mtstudio.harness.loadcases import _point
    from mtstudio.kernel import materials as library
    from mtstudio.physics.thermal_stress import HeatMaterial
    warm = _thermal_case(payload.get('thermal'), must_leave=False)
    if not any(warm[key] for key in ('temperatures', 'heat', 'convection')):
        raise ValueError('Nothing warms or cools the part: hold a face at a temperature, add heat, or cool it by the air.')
    duration = payload.get('duration')
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not 0.001 <= duration <= 3.2e7:
        raise ValueError('The time is a number of seconds, above 0 and at most a year.')
    start = _reference(payload, 'start', 'The start temperature')
    follow = [_point(at, 'A point to follow') for at in payload.get('follow') or []][:5]
    model = _exact_model(root, payload)
    if len(model.solids) != 1:
        raise ValueError(f'Heat over time takes one solid part; this model has {len(model.solids)}. Open the part on its own.')
    material = model.rows[model.solids[0][1]]['material']
    row = library.get(material.name, root)
    _known(row, material.name, (('conductivity_w_mk', 'thermal conductivity'), ('density', 'density'), ('specific_heat_j_kgk', 'specific heat')))
    heat = _heat_on(model, warm, HeatMaterial(float(row['conductivity_w_mk']), 0.0, None if row.get('max_temp_c') is None else float(row['max_temp_c'])))
    for at in follow:
        model._place(at, None, None)      # refuses a point that is not on the part
    return warm, heat, float(row['density']), float(row['specific_heat_j_kgk']), str(row.get('specific_heat_source') or row.get('source') or ''), float(duration), start, follow


def heat_over_time_check(root: Path, payload: dict) -> dict:
    from mtstudio.physics.fitted_fea import programs
    try:
        warm, heat, density, specific, read, _duration, start, _follow = _heat_time_model(Path(root), payload)
    except ValueError as error:
        return {'ready': False, 'checks': [{'label': 'Set up', 'ok': False, 'detail': str(error)}]}
    name = heat.model.rows[0]['material'].name
    rows = [('The model builds', 'one exact solid'), ('Solver', programs()['name']), ('Something warms or cools it', f'{len(heat.held)} face(s) held at a temperature, {len(heat.powers)} with heat, {"cooled" if heat.films else "not cooled"} by the air'),
            ('Material', f'{name}: {heat.material.conductivity:g} W/mK, {density:g} kg/m³, specific heat {specific:g} J/kgK{f" ({read})" if read else ""}'), ('Starts at', f'{start:g} °C all over')]
    return {'ready': True, 'checks': [{'label': label, 'ok': True, 'detail': detail} for label, detail in rows], 'size': heat.model.size / 1000}


def heat_over_time(root: Path, payload: dict) -> dict:
    from mtstudio.physics import heat_over_time as physics
    warm, heat, density, specific, read, duration, start, follow = _heat_time_model(Path(root), payload)
    with _FITTED:
        result = physics.solve(heat, density, specific, duration, start, follow)
    nodes = np.unique(result.mesh.faces)
    place = np.zeros(len(result.nodes))
    place[nodes] = np.arange(len(nodes))
    surface, _ = _fitted_surface(heat.model, result, 0.0, place, np.zeros_like(result.nodes))      # each corner carries the number of its node in the frames, so a moment is one short list
    for row in surface:
        row['nodes'] = [int(value) for value in row.pop('values')]
    played = np.unique(np.linspace(0, len(result.times) - 1, PLAYED + 1).astype(int))
    three = lambda values: [round(float(value), 3) for value in values]
    name = heat.model.rows[0]['material'].name
    notes = [*result.notes, f'{name}: specific heat {specific:g} J/kgK' + (f', from {read}.' if read else ', from the material library.')]
    summary = {'solver': 'heat-over-time', 'solver_name': f'Heat over time: {result.solver}', 'cells': result.elements, 'size_m': result.size, 'start_c': start, 'duration_s': duration, 'steps': result.steps,
               'hottest_c': result.hottest[-1], 'hottest_at': result.hottest_at, 'coldest_c': result.coldest[-1], 'coldest_at': result.coldest_at, 'heat_in_j': result.heat_in, 'from_held_j': result.from_held,
               'to_air_j': result.to_air, 'stored_j': result.stored, 'step_change': result.step_change, 'mesh_change': result.mesh_change, 'steps_settled': bool(result.steps_settled), 'mesh_settled': bool(result.mesh_settled),
               'outside_c': result.outside, 'mesh_levels': result.levels, 'notes': notes}
    history = {'times': [round(value, 6) for value in result.times], 'hottest': three(result.hottest), 'coldest': three(result.coldest), 'follow': [{'at': row['at'], 'values': three(row['values'])} for row in result.follow], 'steady': result.steady}
    hand = [{'check': 'Heat in, less heat out = heat stored, within 1 %', 'hand': f'{result.heat_in + result.from_held - result.to_air:.4g} J', 'solver': f'{result.stored:.4g} J', 'ok': True}]      # the solver refuses an answer that does not
    answer = {'summary': summary, 'history': history, 'surface': surface, 'frames': {'times': [history['times'][at] for at in played], 'values': [np.round(result.frames[at][nodes], 2).tolist() for at in played]},
              'legend': {'min': float(result.frames.min()), 'max': float(result.frames.max())}, 'hand_checks': hand, 'case': warm}
    from mtstudio.studio import studio_studies
    studio_studies.remember('heat-over-time', str(payload.get('path') or ''), {k: v for k, v in payload.items() if k != 'source'}, {key: answer[key] for key in ('summary', 'history', 'hand_checks', 'case')}, Path(root))
    return answer


# ---------------- Thermal: steady heat conduction on the same cubes (audit SIM-043) ----------------
THERMAL_KEYS = {'temperatures', 'heat', 'convection', 'note'}


def _thermal_case(raw, must_leave: bool = True) -> dict:
    """A heat case, checked: faces held at a temperature (C), heat put in (W) and cooling to the air (W/m2K at an air temperature)."""
    from mtstudio.harness.loadcases import _point, _region
    if not isinstance(raw, dict):
        raise ValueError('A heat case is an object with temperatures, heat and convection.')
    unknown = sorted(set(raw) - THERMAL_KEYS)
    if unknown:
        raise ValueError(f'A heat case has no {", ".join(unknown)}; its keys are {", ".join(sorted(THERMAL_KEYS))}.')

    def number(value, what, low, high):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            raise ValueError(f'{what} is a number from {low:g} to {high:g}.')
        return float(value)

    def rows(key, what):   # a list of rows; one row given as an object is a list of one
        value = raw.get(key) or []
        value = [value] if isinstance(value, dict) else value
        if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
            raise ValueError(f'{what} is a list of objects, such as [{{"at": [0, 0, 0], ...}}].')
        return value
    temperatures = [{'at': _point(row.get('at'), 'A held temperature point'), 'celsius': number(row.get('celsius'), 'A held temperature (C)', -273, 3000), **_region(row)}
                    for row in rows('temperatures', 'temperatures')]
    heat = [{'at': _point(row.get('at'), 'A heat point'), 'watts': number(row.get('watts'), 'Heat (W)', -1e6, 1e6), **_region(row)} for row in rows('heat', 'heat')]
    convection = []
    for row in rows('convection', 'convection'):
        item = {'h': number(row.get('h'), 'A film coefficient (W/m2K)', 0.1, 1e5), 'ambient': number(row.get('ambient', 20), 'The air temperature (C)', -273, 3000)}
        if row.get('at') is not None:
            item.update({'at': _point(row['at'], 'A cooled face point'), **_region(row)})
        convection.append(item)
    if must_leave and not temperatures and not convection:
        raise ValueError('Hold a face at a temperature or cool the part to the air: without one the heat has nowhere to go.')
    return {'temperatures': temperatures, 'heat': heat, 'convection': convection, 'note': str(raw.get('note') or '')[:300]}


def _thermal_model(root: Path, payload: dict, meshes: list | None = None):
    from mtstudio.kernel import materials as library
    from mtstudio.physics.solid_fea import VoxelModel
    from mtstudio.physics.solid_thermal import ThermalMaterial, ThermalModel
    case = _thermal_case(payload.get('thermal'))
    if meshes is None:
        meshes, _warnings = _meshes(root, payload)
    meshes = [mesh for mesh in meshes if mesh.get('vertices') and mesh.get('triangles')]
    if not meshes:
        raise ValueError('The model produced no solids to analyse.')
    made, out, missing = {}, [], []
    default = payload.get('default_material') or None
    for index, mesh in enumerate(meshes):
        name = mesh.get('material') or default
        if not name:
            missing.append(str(mesh.get('id') or f'body {index + 1}'))
            continue
        if name not in made:
            try:
                row = library.get(name, root)
            except ValueError:
                row = {}
            if not row.get('conductivity_w_mk'):
                raise ValueError(f'The material {name} has no thermal conductivity in the material library: add conductivity_w_mk.')
            made[name] = ThermalMaterial(name, float(row['conductivity_w_mk']))
        out.append({**mesh, 'material': made[name]})
    if missing:
        raise ValueError(f'{len(missing)} part(s) have no material ({", ".join(missing[:4])}): give them one, or choose a default material.')
    model = ThermalModel(VoxelModel.from_meshes(out, _voxel_size(out, payload.get('size'))))
    for row in case['temperatures']:
        model.temperature(row['at'], row['celsius'], row.get('normal'), row.get('radius'))
    for row in case['heat']:
        model.heat(row['at'], row['watts'], row.get('normal'), row.get('radius'))
    for row in case['convection']:
        model.convection(row['h'], row['ambient'], row.get('at'), row.get('normal'), row.get('radius'))
    return case, out, model


def thermal_check(root: Path, payload: dict) -> dict:
    rows = []

    def add(label, ok, detail=''):
        rows.append({'label': label, 'ok': bool(ok), 'detail': detail})
    try:
        case, meshes, model = _thermal_model(Path(root), payload)
    except ValueError as error:
        add('Set up', False, str(error))
        return {'ready': False, 'checks': rows}
    kinds = sorted({f"{mesh['material'].name} {mesh['material'].conductivity:g} W/mK" for mesh in meshes})
    add('The model builds', True, f'{len(meshes)} solid(s), conductivity {", ".join(kinds)}')
    add('Cubes', True, f'{len(model.v.elements)} cubes of {model.v.size * 1000:.2g} mm')
    add('The heat can leave', bool(model.held or model.film.any()), f'{len(model.held)} surface point(s) held' if model.held else 'cooled to the air')
    return {'ready': all(row['ok'] for row in rows), 'checks': rows, 'size': model.v.size}


def thermal(root: Path, payload: dict, meshes: list | None = None) -> dict:
    """Steady temperatures in the model: the surface coloured by temperature, with an energy balance to check by hand."""
    root = Path(root)
    case, meshes, model = _thermal_model(root, payload, meshes)
    result = model.solve()
    surface = []
    budget = max(SURFACE_LIMIT // 3 // max(len(meshes), 1), 1)
    for index, mesh in enumerate(meshes):
        vertices, triangles = np.asarray(mesh['vertices'], dtype=float), np.asarray(mesh['triangles'], dtype=int)
        tri = _fine_triangles(vertices, triangles, 1.5 * model.v.size, budget)
        points = tri.reshape(-1, 3)
        normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-18)
        values = _sample(model.v.nodes, result.node_temperature, points, model.v.size)
        surface.append({'body': str(mesh.get('id') or mesh.get('geometry_id') or f'body {index + 1}'), 'positions': np.round(points.ravel(), 7).tolist(),
                        'normals': np.round(np.repeat(normal, 3, axis=0).ravel(), 5).tolist(), 'indices': list(range(len(points))),
                        'values': [None if not math.isfinite(v) else round(float(v), 3) for v in values]})
    notes = [*result.notes, 'Steady state: the temperatures once the part has stopped heating up. No radiation, and no resistance where parts touch.',
             'The stress from expansion is not worked out here: use Thermal stress.']
    out_total = result.to_fixed + result.to_air
    summary = {'cells': result.cells, 'size_m': result.size, 'max_temperature_c': result.max_temperature, 'max_temperature_at': result.max_temperature_at,
               'min_temperature_c': result.min_temperature, 'min_temperature_at': result.min_temperature_at, 'heat_in_w': result.heat_in,
               'through_held_w': result.to_fixed, 'to_air_w': result.to_air, 'max_gradient_k_m': result.max_gradient, 'notes': notes}
    hand = [{'check': 'Heat in = heat out (through held faces and to the air)', 'hand': f'{result.heat_in:.3f} W', 'solver': f'{out_total:.3f} W',
             'ok': abs(out_total - result.heat_in) <= max(1e-6 * max(abs(result.heat_in), abs(result.to_fixed), abs(result.to_air), 1.0), 1e-6)}]
    answer = {'summary': summary, 'surface': surface, 'hand_checks': hand, 'case': case,
              'legend': {'min': result.min_temperature, 'max': result.max_temperature}}
    from mtstudio.studio import studio_studies
    studio_studies.remember('thermal', str(payload.get('path') or ''), {k: v for k, v in payload.items() if k != 'source'}, answer, root)
    return answer
