"""Buckling of one solid part: at how many times this load a perfect part would suddenly fold, by CalculiX on the fitted mesh (fitted_fea).

A linear buckling analysis: the stress under the load as it is (the static step), then the factors on that load at which another shape carries it
just as well, and those shapes. Solved on two meshes, one thread. All loads grow together, self-weight too.

What it is not: real parts are never quite straight and never loaded quite in the middle, so they fold below this load. How far below is not known
here, and no factor for it is made up. Yielding is not in it either: the load at which the peak stress reaches the yield strength is given beside it.

CalculiX's own negative factors are not used. For a load with no buckling in its own direction (a pulled bar) it returns numbers like -4e7 where -1
is right (tested 2026-12-24). The reversed load is solved as a run of its own instead.
"""
from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from mtstudio.physics.fitted_fea import (AROUND, GRAVITY, MAX_COARSE, MM, REFINE, SETTLED, TIME_LIMIT, FittedModel, Mesh, Unsupported, _balanced, _num, _read_dat, _read_frd,
                                         _run, _von_mises, _weights, programs)

MODES = 3
MAX_ELEMENTS = 45000      # on the finer mesh
FAR = 1000.0              # a factor above this is no buckling: it is also where the solver's rubbish starts
ITERATIONS = 100
CLOSE = 2.0               # buckling and yielding within this many times each other work together
UNSURE = 3.0              # a peak stress at a support is not a true value: yielding is said to come first only when buckling is further off than this


@dataclass
class BucklingResult:
    factors: list                        # positive, smallest first: this many times the load
    shapes: list                         # (n, 3) per factor, the most movement 1
    reversed_factor: float | None        # negative: only if the load is turned round
    change: float | None                 # of the first factor between the two meshes
    levels: list
    first: str                           # 'buckling', 'yielding', 'unsure' or '' (no yield strength, or nothing buckles)
    yield_factor: float | None
    max_von_mises: float                 # Pa, under the load as it is
    peak_at_support: bool
    max_displacement: float              # m, under the load as it is
    reaction: list
    applied: list
    solver: str
    mesh: Mesh
    node_von_mises: np.ndarray
    notes: list = field(default_factory=list)

    @property
    def factor(self) -> float | None:
        return self.factors[0] if self.factors else None

    @property
    def settled(self) -> bool:
        return self.change is None or abs(self.change) <= SETTLED

    @property
    def nodes(self) -> np.ndarray:
        return self.mesh.nodes / MM

    @property
    def size(self) -> float:
        return self.mesh.size / MM

    @property
    def elements(self) -> int:
        return len(self.mesh.tets)


def solve(model: FittedModel, gravity: float = 0.0, modes: int = MODES) -> BucklingResult:
    if not model.supports:
        raise Unsupported('Add a support: without one the part just moves.')
    if len(model.solids) != 1:
        raise Unsupported(f'Buckling takes one solid part; this model has {len(model.solids)}. Open the part on its own.')
    if not model.loads and not gravity:
        raise Unsupported('Add a load, or turn on self-weight.')
    found = programs()
    material = model.rows[model.solids[0][1]]['material']
    runs, size, most = [], model.size, MAX_COARSE
    with tempfile.TemporaryDirectory(prefix='mt-buckling-', ignore_cleanup_errors=True) as name:
        folder = Path(name)
        model._write_solid(folder)
        for around in AROUND:
            mesh = model._mesh(folder, found['gmsh'], size, around, most)
            held, force = model._boundary(mesh)
            model._holds(mesh, held)
            if gravity:
                np.add.at(force[:, 2], mesh.tets.ravel(), (-GRAVITY * MM * gravity * material.density * 1e-12 * _weights(mesh.nodes, mesh.tets)).ravel())
            runs.append((mesh, held, _once(folder, found['ccx'], mesh, held, force, material, modes)))
            size, most = mesh.size / REFINE, MAX_ELEMENTS
        # the load turned round, on the first mesh: enough to tell which way it folds
        mesh, held = runs[0][:2]
        force = model._boundary(mesh)[1]
        if gravity:
            np.add.at(force[:, 2], mesh.tets.ravel(), (-GRAVITY * MM * gravity * material.density * 1e-12 * _weights(mesh.nodes, mesh.tets)).ravel())
        turned = _once(folder, found['ccx'], mesh, held, -force, material, 1)['factors']
    return _result(model, runs, turned, material, found['name'], gravity)


def _once(folder: Path, command: list, mesh: Mesh, held: np.ndarray, force: np.ndarray, material, modes: int) -> dict:
    count = len(mesh.nodes)
    loads = [f'{n + 1},{axis + 1},{_num(force[n, axis])}' for n in np.nonzero(np.abs(force).sum(axis=1))[0] for axis in range(3) if force[n, axis]]
    any_held = np.nonzero(held.any(axis=1))[0]
    lines = ['*NODE, NSET=ALL'] + [f'{n + 1},{_num(x)},{_num(y)},{_num(z)}' for n, (x, y, z) in enumerate(mesh.nodes.tolist())]
    lines += ['*ELEMENT, TYPE=C3D10, ELSET=PART'] + [','.join(map(str, [e + 1, *row])) for e, row in enumerate((mesh.tets + 1).tolist())]
    lines += ['*MATERIAL, NAME=M', '*ELASTIC', f'{_num(material.youngs / 1e6)},{_num(material.poisson)}', '*SOLID SECTION, ELSET=PART, MATERIAL=M']
    lines += ['*NSET, NSET=HELD'] + [str(n + 1) for n in any_held] + ['*BOUNDARY'] + [f'{n + 1},{axis + 1},{axis + 1}' for n in any_held for axis in range(3) if held[n, axis]]
    lines += ['*STEP', '*STATIC, SOLVER=SPOOLES', '*CLOAD', *loads, '*NODE FILE', 'U', '*EL FILE', 'S', '*NODE PRINT, NSET=HELD', 'RF', '*END STEP']
    lines += ['*STEP', '*BUCKLE, SOLVER=SPOOLES', f'{modes},1e-6,,{ITERATIONS}', '*CLOAD', *loads, '*NODE FILE', 'U', '*END STEP']
    for old in folder.glob('job.*'):
        old.unlink()
    (folder / 'job.inp').write_text('\n'.join(lines) + '\n', encoding='ascii')
    done = _run([*command, 'job'], folder, TIME_LIMIT, 'CalculiX')
    said = [line.strip(' *') for line in done.stdout.splitlines() if '*ERROR' in line]
    fields = _read_frd(folder / 'job.frd', count)
    text = (folder / 'job.dat').read_text(encoding='utf-8', errors='replace') if (folder / 'job.dat').is_file() else ''
    if fields is None or not np.all(np.isfinite(fields[0])) or 'B U C K L I N G' not in text:
        raise ValueError(f'CalculiX could not solve this part: {said[0] if said else f"it stopped with code {done.returncode}"}.')
    reaction = np.where(held, _read_dat(folder / 'job.dat', count)[0] - force, 0.0).sum(axis=0)
    _balanced(reaction, force)
    factors = _believed(_read_factors(text))
    return {'factors': factors, 'shapes': _read_shapes(folder / 'job.frd', count, factors), 'moves': fields[0], 'stress': fields[1], 'reaction': reaction, 'applied': force.sum(axis=0)}


# ---- what CalculiX writes ------------------------------------------------------------------------------------------------
def _read_factors(text: str) -> list:
    table = text[text.find('B U C K L I N G'):].split('E I G E N V A L U E')[0]
    return [float(value) for value in re.findall(r'^\s*\d+\s+(-?\d\.\d+E[+-]\d+)\s*$', table, re.M)]


def _believed(factors: list) -> list:
    """The factors that are buckling. A run that found some gives them smallest first, all above zero; after the first that breaks that, the rest is rubbish."""
    out = []
    for value in factors:
        if not 0 < value <= FAR or (out and value < out[-1] * (1 - 1e-6)):
            break
        out.append(value)
    return out


def _read_shapes(path: Path, count: int, factors: list) -> list:
    """The shape written with each factor, its most movement made 1. The file has the static step first, then the part at rest, then the shapes in order."""
    shapes, number, current = {}, None, None
    with open(path, encoding='utf-8', errors='replace') as stream:
        for line in stream:
            head = line[:3]
            if line[:7] == '  100CL':
                number = (int(line[7:12]), float(line[12:24]))
            elif head == ' -4':
                current = shapes.setdefault(number, np.zeros((count, 3))) if line.split()[1] == 'DISP' else None
            elif head == ' -1' and current is not None:
                current[int(line[3:13]) - 1] = [float(line[at:at + 12]) for at in (13, 25, 37)]
            elif head == ' -3':
                current = None
    found = [(value, shape) for (_, value), shape in list(shapes.items())[2:]][:len(factors)]
    if len(found) != len(factors) or any(abs(value - factor) > 1e-4 * factor for (value, _), factor in zip(found, factors)):
        raise ValueError('CalculiX did not write every buckling shape. Nothing is shown.')
    return [shape / max(np.linalg.norm(shape, axis=1).max(), 1e-30) for _, shape in found]


# ---- the answer ----------------------------------------------------------------------------------------------------------
def _which_first(factor, yielding, at_support: bool) -> str:
    if factor is None or yielding is None:
        return ''
    if factor <= yielding:
        return 'buckling'
    return 'unsure' if at_support and factor < UNSURE * yielding else 'yielding'


def _result(model, runs, turned, material, solver, gravity) -> BucklingResult:
    (coarse, _, before), (mesh, held, run) = runs
    factors, notes = run['factors'], list(model.notes)
    if bool(factors) != bool(before['factors']):
        raise ValueError('The two meshes do not agree on whether the part buckles, so nothing is shown. Give a smaller element size.')
    change = 1 - before['factors'][0] / factors[0] if factors else None
    stress = _von_mises(run['stress'])
    peak = int(stress.argmax())
    at_support, most = bool(held[peak].any()), float(stress[peak]) * 1e6
    yielding = material.yield_strength / most if material.yield_strength and most > 0 else None
    first = _which_first(factors[0] if factors else None, yielding, at_support)
    if change is not None and abs(change) > SETTLED:
        notes.insert(0, f'The factor has not settled: it changed by {abs(change) * 100:.0f} % between the two meshes (more than {SETTLED * 100:.0f} %). Give a smaller element size.')
    if factors:
        notes.append('This is the load at which a perfect part folds. Real parts fold below it, because they are never quite straight and never loaded quite in the middle. How far below is not known here.')
    else:
        notes.append(f'No buckling found below {FAR:g} times this load.')
    if not material.yield_strength:
        notes.append(f'{material.name} has no yield strength in the material library, so whether it yields before it buckles is not known.')
    elif at_support and first != 'buckling':
        notes.append('The peak stress is at the edge of a support, where it has no true value' + (', so which comes first is not certain.' if first == 'unsure' else ': the part as a whole yields at a higher load than said.'))
    if factors and yielding and 1 / CLOSE < factors[0] / yielding < CLOSE:
        notes.append('Buckling and yielding are close to each other. Then they work together, and the part gives way below both.')
    if turned:
        notes.append(f'Turned round, the load would buckle the part at {turned[0]:.3g} times its size (written as the factor -{turned[0]:.3g}). As it is, it does not do that.')
    if gravity:
        notes.append('The factor counts for all loads together, self-weight too.')
    if len(mesh.tets) < 1.3 * len(coarse.tets):
        notes.append('The second mesh is hardly finer than the first, so the change in the factor says little.')
    levels = [{'size_m': m.size / MM, 'elements': len(m.tets), 'factor': r['factors'][0] if r['factors'] else None} for m, _, r in runs]
    return BucklingResult(factors, run['shapes'], -turned[0] if turned else None, change, levels, first, yielding, most, at_support, float(np.linalg.norm(run['moves'], axis=1).max()) / MM,
                          run['reaction'].tolist(), run['applied'].tolist(), solver, mesh, stress * 1e6, notes)
