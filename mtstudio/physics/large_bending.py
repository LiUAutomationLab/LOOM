"""Bending and yielding of one solid part: the fitted mesh, solved by CalculiX with large movement and plastic material, the load put on in steps.

Where Solid stress is linear (twice the load, twice the movement), here the shape at each step is the bent one, and metal that reaches its yield
strength stretches for good. The load is put on in steps, then taken off again, so what stays is the permanent movement.

Yield data is never made up: a stress-strain curve in the material library is used as it is; without one, the yield strength with no hardening
(the metal carries no more than that); without either, or in a material that does not yield as metals do (glass, wood, rubber), large bending only.
One mesh, one thread (see fitted_fea), one part, no contact. Loads keep their direction while the part bends.
"""
from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from mtstudio.physics.fitted_fea import GRAVITY, MM, FittedModel, Mesh, Unsupported, _balanced, _num, _run, _von_mises, _weights, programs

MAX_ELEMENTS = 12000
AROUND = 10
FIRST_STEP, LEAST_STEP = 0.05, 1e-4      # of the whole load
STEPS = 300                              # at most, putting the load on
TIGHT = '1e-5,1e-4,,,1e-4,1e-5,1e-3,1e-8'   # what counts as converged: CalculiX's own 0.5 % left an elastic beam 0.4 % bent with the load off
SOLVE_LIMIT = 1800                       # seconds
YIELDED = 1e-5                           # plastic strain: less is rounding in the solver
YIELDS = ('metal', 'polymer', '')        # library categories whose yield strength means yielding ('' : a material of one's own)


@dataclass
class Frame:
    time: float                  # 0 to 1 the load going on, 1 to 2 coming off
    moves: np.ndarray            # (n, 3) mm
    stress: np.ndarray           # (n, 6) MPa
    plastic: np.ndarray          # (n,) equivalent plastic strain

    @property
    def share(self) -> float:
        """The share of the load that is on."""
        return self.time if self.time <= 1 else 2 - self.time


@dataclass
class LargeResult:
    size: float                          # m
    elements: int
    solver: str
    material_note: str
    yields: bool                         # False: large bending only
    reached: float                       # share of the load that was put on before the solver stopped (1.0: all of it)
    history: list                        # [{share, movement_m, max_von_mises, plastic_strain, yielded_share, coming_off}]
    first_yield: float | None            # share of the load at which the first point yields
    max_displacement: float              # m, at the most load
    max_displacement_at: list
    max_von_mises: float                 # Pa
    max_plastic_strain: float
    yielded_share: float                 # of the volume
    permanent: float | None              # m, the most movement left with the load off; None when the load was not all put on
    reaction: list                       # N, at the most load
    applied: list
    mesh: Mesh
    node_von_mises: np.ndarray           # Pa, at the most load
    node_plastic: np.ndarray
    displacements: np.ndarray            # m, at the most load
    left: np.ndarray | None              # m, with the load off
    frames: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def nodes(self) -> np.ndarray:
        return self.mesh.nodes / MM

    @property
    def complete(self) -> bool:
        return self.reached >= 1.0


def _finer(curve, parts: int = 8) -> list:
    """The curve with points between its own: a straight line in the test's numbers is not one in true stress and strain, and the corner cut was 4 % of the stretch."""
    out = [curve[0]]
    for (e0, s0), (e1, s1) in zip(curve, curve[1:]):
        out += [(e0 + (e1 - e0) * step / parts, s0 + (s1 - s0) * step / parts) for step in range(1, parts + 1)]
    return out


def plastic_rows(material) -> tuple[list, str]:
    """([(true stress MPa, true plastic strain)], what was used, in words). No rows: the material only bends elastically here."""
    name, youngs = material.name, material.youngs / 1e6
    if material.curve:
        rows, before = [], -1.0
        for strain, stress in _finer(material.curve):         # as a tensile test gives them: of the first length and area
            true, total = stress / 1e6 * (1 + strain), float(np.log1p(strain))
            left = total - true / youngs
            if not rows:
                if left > 0.002:
                    raise ValueError(f'The stress-strain curve of {name} must start where yielding starts: its first point is already {left * 100:.2f} % past the elastic line.')
                left = 0.0
            if left <= before or true < (rows[-1][0] if rows else 0):
                raise ValueError(f'The stress-strain curve of {name} must rise in strain and not fall in stress, and lie to the right of the elastic line.')
            rows.append((true, left))
            before = left
        return rows, f'{name}: the stress-strain curve of the material library ({len(material.curve)} points).'
    if not material.yield_strength:
        return [], f'{name} has no yield strength in the material library: large bending only, yielding is not looked at.'
    if material.category not in YIELDS:
        return [], f'{name} does not yield as metals do (its category is {material.category}): large bending only, yielding is not looked at.'
    return [(material.yield_strength / 1e6, 0.0)], (f'{name} has no stress-strain curve in the material library: its yield strength ({material.yield_strength / 1e6:g} MPa) is used '
                                                    'with no hardening, so the yielded metal carries no more than that.')


def solve(model: FittedModel, gravity: float = 0.0) -> LargeResult:
    if not model.supports:
        raise Unsupported('Add a support: without one the part just moves.')
    if len(model.solids) != 1:
        raise Unsupported(f'Bending and yielding takes one solid part; this model has {len(model.solids)}. Open the part on its own.')
    if not model.loads and not gravity:
        raise Unsupported('Add a load, or turn on self-weight.')
    found = programs()
    material = model.rows[model.solids[0][1]]['material']
    plastic, said = plastic_rows(material)
    with tempfile.TemporaryDirectory(prefix='mt-large-', ignore_cleanup_errors=True) as name:
        folder = Path(name)
        model._write_solid(folder)
        mesh = model._mesh(folder, found['gmsh'], model.size / 1.6 if model.given else model.size, AROUND, MAX_ELEMENTS)
        held, force = model._boundary(mesh)
        model._holds(mesh, held)
        weight = np.zeros((len(mesh.nodes), 3))
        if gravity:
            np.add.at(weight[:, 2], mesh.tets.ravel(), (-GRAVITY * MM * gravity * material.density * 1e-12 * _weights(mesh.nodes, mesh.tets)).ravel())
        (folder / 'job.inp').write_text(_deck(mesh, held, force + weight, material, plastic), encoding='ascii')
        done = _run([*found['ccx'], 'job'], folder, SOLVE_LIMIT, 'CalculiX')
        times = _read_sta(folder / 'job.sta')
        frames = _read_frames(folder / 'job.frd', len(mesh.nodes), times)
        reactions = _read_reactions(folder / 'job.dat')
    if not frames:
        errors = [line.strip(' *') for line in done.stdout.splitlines() if '*ERROR' in line]
        raise ValueError(f'CalculiX could not take even the first step of the load ({errors[0] if errors else f"it stopped with code {done.returncode}"}). Check the supports, or give a smaller load.')
    return _result(model, mesh, found['name'], said, plastic, material, held, force + weight, frames, reactions)


def _deck(mesh: Mesh, held: np.ndarray, force: np.ndarray, material, plastic: list) -> str:
    lines = ['*NODE, NSET=ALL'] + [f'{n + 1},{_num(x)},{_num(y)},{_num(z)}' for n, (x, y, z) in enumerate(mesh.nodes.tolist())]
    lines += ['*ELEMENT, TYPE=C3D10, ELSET=PART'] + [','.join(map(str, [e + 1, *row])) for e, row in enumerate((mesh.tets + 1).tolist())]
    lines += ['*MATERIAL, NAME=M', '*ELASTIC', f'{_num(material.youngs / 1e6)},{_num(material.poisson)}']
    if plastic:
        lines += ['*PLASTIC'] + [f'{_num(stress)},{_num(strain)}' for stress, strain in plastic]
    lines += ['*SOLID SECTION, ELSET=PART, MATERIAL=M']
    any_held = np.nonzero(held.any(axis=1))[0]
    lines += ['*NSET, NSET=HELD'] + [str(n + 1) for n in any_held] + ['*BOUNDARY'] + [f'{n + 1},{axis + 1},{axis + 1}' for n in any_held for axis in range(3) if held[n, axis]]
    loaded = [(n, axis) for n in np.nonzero(np.abs(force).sum(axis=1))[0] for axis in range(3) if force[n, axis]]      # the weight is among them, node by node
    lines += [f'*STEP, NLGEOM, INC={STEPS}', '*CONTROLS, PARAMETERS=FIELD', TIGHT, '*STATIC, SOLVER=SPOOLES', f'{FIRST_STEP},1.,{LEAST_STEP},{FIRST_STEP}', '*CLOAD']
    lines += [f'{n + 1},{axis + 1},{_num(force[n, axis])}' for n, axis in loaded]
    lines += ['*NODE FILE', 'U', '*EL FILE', 'S,PEEQ' if plastic else 'S', '*NODE PRINT, NSET=HELD', 'RF', '*END STEP']
    lines += [f'*STEP, NLGEOM, INC={STEPS}', '*CONTROLS, PARAMETERS=FIELD', TIGHT, '*STATIC, SOLVER=SPOOLES', f'0.2,1.,{LEAST_STEP},0.25', '*CLOAD'] + [f'{n + 1},{axis + 1},0.' for n, axis in loaded] + ['*END STEP']
    return '\n'.join(lines) + '\n'


# ---- what CalculiX writes, step by step ----------------------------------------------------------------------------------
def _read_sta(path: Path) -> list:
    """The times of the steps that converged. What the solver leaves behind for a step that did not is not among them."""
    out = []
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []:
        row = line.split()
        if len(row) == 7 and row[0].isdigit() and row[1].isdigit() and row[2].isdigit():
            out.append(float(row[4]))
    return out


def _is_among(time: float, times: list) -> bool:
    return any(abs(time - other) <= 2e-6 * max(1.0, other) for other in times)


def _read_frames(path: Path, count: int, times: list) -> list:
    """The converged frames, in order; the first is the part at rest."""
    zero = np.zeros((count, 3))
    out, now, current, row_of = [], None, None, {'DISP': 3, 'STRESS': 6, 'PE': 1}
    found: list = []
    if not path.is_file() or not times:
        return []
    with open(path, encoding='utf-8', errors='replace') as stream:
        for line in stream:
            head = line[:3]
            if line[:7] == '  100CL':
                time = float(line[12:24])
                if now is None or time != now[0]:
                    now = (time, {})
                    found.append(now)
            elif head == ' -4' and now is not None:
                name = line.split()[1]
                current = now[1].setdefault(name, np.zeros((count, row_of[name]))) if name in row_of and name not in now[1] else None
            elif head == ' -1' and current is not None:
                width = current.shape[1]
                values = [float(line[at:at + 12]) for at in range(13, min(len(line.rstrip()) - 11, 13 + 12 * width), 12)]
                current[int(line[3:13]) - 1, :len(values)] = values
            elif head == ' -3':
                current = None
    for time, fields in found:
        if _is_among(time, times) and 'DISP' in fields and 'STRESS' in fields:
            out.append(Frame(time, fields['DISP'], fields['STRESS'], np.maximum(fields.get('PE', np.zeros((count, 1)))[:, 0], 0.0)))
    return [Frame(0.0, zero, np.zeros((count, 6)), np.zeros(count)), *out] if out else []


def _read_reactions(path: Path) -> list:
    """[(time, {node: force})] at the held nodes."""
    out = []
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []:
        text = line.strip()
        if text.startswith('forces'):
            out.append((float(re.search(r'time\s+(\S+)', text).group(1)), {}))
        elif text and out:
            row = text.split()
            if len(row) == 4 and row[0].isdigit():
                out[-1][1][int(row[0]) - 1] = [float(value) for value in row[1:]]
    return out


# ---- the answer ----------------------------------------------------------------------------------------------------------
def _first_yield(frames: list, limit: float) -> float | None:
    """The share of the load at which the most stressed point reaches the yield strength, carried on from the last two steps before any yielding."""
    most = [float(_von_mises(frame.stress).max()) for frame in frames]
    for index, value in enumerate(most):
        if value >= limit * (1 - 1e-6):
            if index < 2:
                return frames[1].time * limit / most[1]
            slope = (most[index - 1] - most[index - 2]) / (frames[index - 1].time - frames[index - 2].time)
            return min(frames[index].time, frames[index - 1].time + (limit - most[index - 1]) / slope) if slope > 0 else frames[index].time
    return None


def _shown_stress(frame: Frame, plastic: list) -> np.ndarray:
    """Von Mises stress at the nodes, MPa. CalculiX works it out inside the elements and carries it out to the surface in a straight line, which where the
    metal yields lands above what the metal can carry: there it is what the metal carries at its plastic strain."""
    stress = _von_mises(frame.stress)
    if not plastic:
        return stress
    carries, strain = np.array(plastic).T
    return np.minimum(stress, np.interp(frame.plastic, strain, carries))


def _result(model, mesh, solver, said, plastic, material, held, outside, frames, reactions) -> LargeResult:
    yields = bool(plastic)
    total, scale = outside.sum(axis=0), float(np.linalg.norm(outside, axis=1).sum())
    pushed = {}
    for frame in frames[1:]:                     # every step must balance, not only the last
        printed = next((rows for time, rows in reactions if abs(time - frame.time) <= 2e-6 * max(1.0, frame.time)), None)
        if printed is None:
            raise ValueError('CalculiX did not write the forces at the supports, so the answer cannot be checked. Nothing is shown.')
        at = np.array(list(printed))
        reaction = np.where(held[at], np.array(list(printed.values())) - frame.share * outside[at], 0.0).sum(axis=0)
        _balanced(reaction, frame.share * outside, scale)
        pushed[frame.time] = reaction
    on, off = [frame for frame in frames if frame.time <= 1 + 1e-9], [frame for frame in frames if frame.time > 1 + 1e-9]
    top = on[-1]
    reached = min(1.0, top.time)
    if reached > 1 - 1e-6:
        reached = 1.0
    volume = np.bincount(mesh.tets.ravel(), _weights(mesh.nodes, mesh.tets).ravel(), len(mesh.nodes))
    share = lambda frame: float(np.clip(volume[frame.plastic > YIELDED].sum() / volume.sum(), 0, 1))
    moved = lambda frame: np.linalg.norm(frame.moves, axis=1)
    follow = int(moved(top).argmax())            # the point that moves most under the load is followed all the way
    history = [{'share': round(frame.share, 6), 'movement_m': float(moved(frame)[follow]) / MM, 'max_von_mises': float(_shown_stress(frame, plastic).max()) * 1e6,
                'plastic_strain': float(frame.plastic.max()), 'yielded_share': share(frame), 'coming_off': frame.time > 1 + 1e-9} for frame in frames]
    first = _first_yield(on, (material.curve[0][1] if material.curve else material.yield_strength) / 1e6) if yields else None
    notes = [*model.notes, said]
    unloaded = bool(off) and abs(off[-1].time - 2) < 1e-6
    if reached < 1:
        notes.insert(0, _stopped_short(reached, history))
    elif not unloaded:
        notes.insert(0, 'The solver could not take the load all the way off again, so the permanent movement is not known.')
    if yields and first is None and unloaded:
        notes.append('Nothing yields under this load: the part goes back to its shape.')
    if material.category == 'elastomer':
        notes.append(f'{material.name} is taken as evenly stiff at any stretch. Real rubber and foam are not: past about 10 % strain, take this as a rough guide.')
    if mesh.straightened:
        notes.append(f'{mesh.straightened} elements at tight curves have straight sides.')
    notes.append('Solved on one mesh. Movement and the yielded region are read from it; for a peak stress to rely on, use Solid stress with Fitted mesh.')
    stress = _shown_stress(top, plastic)
    if yields and first is not None:
        notes.append('Where the metal yields, the stress shown is what it carries at that plastic strain.')
    return LargeResult(mesh.size / MM, len(mesh.tets), solver, said, yields, reached, history, first, float(moved(top).max()) / MM, (mesh.nodes[follow] / MM).tolist(),
                       float(stress.max()) * 1e6, float(top.plastic.max()), share(top), float(moved(off[-1]).max()) / MM if unloaded else None, pushed.get(top.time, np.zeros(3)).tolist(),
                       (reached * total).tolist(), mesh, stress * 1e6, top.plastic, top.moves / MM, off[-1].moves / MM if unloaded else None, frames, notes)


def _stopped_short(reached: float, history: list) -> str:
    """Said when the solver could not put the whole load on. It is called a limit only when the part had gone soft first."""
    on = [row for row in history if not row['coming_off']]
    start = on[1]['movement_m'] / on[1]['share']
    last = (on[-1]['movement_m'] - on[-2]['movement_m']) / max(on[-1]['share'] - on[-2]['share'], 1e-12)
    words = f'The solver did not converge past {reached * 100:.1f} % of the load. What is shown is the part at that load, and the permanent movement is not known. '
    if on[-1]['yielded_share'] > 0 and last > 10 * start:
        return words + 'By then it was moving more than ten times as much for each added newton as at the start: it is at, or close to, the most it can carry.'
    return words + 'The part had not gone soft before that, so do not read this as the most it can carry. Try a smaller element size or a smaller load.'
