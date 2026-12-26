"""Thermal stress in one solid part: its steady temperatures, then the movement and stress from expansion, by CalculiX on the fitted mesh (fitted_fea).

    model = FittedModel(...)                    # supports and, if wanted, loads as in Solid stress
    heat = Heat(model, HeatMaterial(k, alpha))  # then heat.temperature(...), heat.power(...), heat.air(...)
    result = solve(heat, reference=20.0)

The same mesh carries both: first the temperatures (faces held at a temperature, heat put in, cooling to the air), then a linear static run with every
point expanded by alpha (T - reference), then the same with the loads added. Two meshes, one thread. Both answers are checked before they are shown: the
heat that goes in comes out, and the supports carry the loads.

What it is not: no heating up over time, no radiation, no contact, one material. Stiffness, conductivity and expansion do not change with temperature,
and the part does not yield. Supports are perfectly stiff, which makes the stress beside them too high.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from mtstudio.physics.fitted_fea import (AROUND, BALANCE, FACES, GRAVITY, MAX_COARSE, MM, REFINE, SETTLED, TIME_LIMIT, FittedModel, Mesh, Unsupported, _face_shares, _num, _run,
                                         _von_mises, _weights, programs)

MAX_ELEMENTS = 50000      # on the finer mesh
AWAY = 2.0                # "away from the supports": further than this many elements of the first mesh
NOTHING = 1e-3            # a stress below this share of E alpha dT is none: how much it changes between meshes says nothing


@dataclass
class HeatMaterial:
    conductivity: float               # W/mK
    expansion: float                  # 1/K
    limit: float | None = None        # C, the highest temperature the library gives for this material


class Heat:
    """What makes the part warm or cold, on the places of a FittedModel."""

    def __init__(self, model: FittedModel, material: HeatMaterial):
        self.model, self.material = model, material
        self.held, self.powers, self.films = [], [], []

    def _place(self, at, normal, radius):
        place = self.model._place(at, normal, radius)
        self.model.others.append((place,))
        return place

    def temperature(self, at, celsius, normal=None, radius=None):
        self.held.append((self._place(at, normal, radius), float(celsius)))

    def power(self, at, watts, normal=None, radius=None):
        self.powers.append((self._place(at, normal, radius), float(watts)))

    def air(self, h, ambient, at=None, normal=None, radius=None):      # no point: every outside face
        self.films.append((None if at is None else self._place(at, normal, radius), float(h), float(ambient)))


@dataclass
class ThermalStressResult:
    reference: float                     # C, where the part is free of stress
    max_temperature: float
    max_temperature_at: list
    min_temperature: float
    min_temperature_at: list
    heat_in: float                       # W
    to_fixed: float                      # W out through held temperatures
    to_air: float                        # W
    max_displacement: float              # m
    max_displacement_at: list
    max_von_mises: float                 # Pa, heat and loads together
    max_von_mises_at: list
    heat_at_peak: float                  # Pa, von Mises at that same point from heat alone
    loads_at_peak: float                 # and from the loads alone
    max_heat: float                      # Pa, the highest anywhere from heat alone
    max_loads: float
    away: float | None                   # Pa, the highest further than AWAY elements from every support
    peak_at_support: bool
    safety_factor: float | None
    changes: dict                        # temperature, movement, stress, away: between the two meshes, a share
    levels: list
    reaction: list                       # N, all supports
    applied: list
    pull: float                          # N, what the supports push with in all, both ways
    solver: str
    mesh: Mesh
    temperatures: np.ndarray
    node_von_mises: np.ndarray           # Pa
    node_stress: np.ndarray              # Pa: xx yy zz xy yz zx
    displacements: np.ndarray            # m
    notes: list = field(default_factory=list)

    @property
    def settled(self) -> bool:
        return all(value is None or abs(value) <= SETTLED for value in self.changes.values())

    @property
    def nodes(self) -> np.ndarray:
        return self.mesh.nodes / MM

    @property
    def size(self) -> float:
        return self.mesh.size / MM

    @property
    def elements(self) -> int:
        return len(self.mesh.tets)


def solve(heat: Heat, reference: float = 20.0, gravity: float = 0.0) -> ThermalStressResult:
    model = heat.model
    if len(model.solids) != 1:
        raise Unsupported(f'Thermal stress takes one solid part; this model has {len(model.solids)}. Open the part on its own.')
    if not model.supports:
        raise Unsupported('Add a support: without one the part just moves.')
    if not heat.held and not heat.films:
        raise Unsupported('Hold a face at a temperature or add cooling to the air: without one the heat has nowhere to go.')
    found, material = programs(), model.rows[model.solids[0][1]]['material']
    runs, size, most = [], model.size, MAX_COARSE
    with tempfile.TemporaryDirectory(prefix='mt-thermal-stress-', ignore_cleanup_errors=True) as name:
        folder = Path(name)
        model._write_solid(folder)
        for around in AROUND:
            mesh = model._mesh(folder, found['gmsh'], size, around, most)
            held, force = model._boundary(mesh)
            model._holds(mesh, held)
            if gravity:
                np.add.at(force[:, 2], mesh.tets.ravel(), (-GRAVITY * MM * gravity * material.density * 1e-12 * _weights(mesh.nodes, mesh.tets)).ravel())
            warm = _temperatures(folder, found['ccx'], mesh, heat)
            runs.append((mesh, held, warm, _stresses(folder, found['ccx'], mesh, held, force, material, heat.material.expansion, warm['temperature'], reference)))
            size, most = mesh.size / REFINE, MAX_ELEMENTS
    return _result(heat, runs, reference, material, found['name'], gravity)


# ---- the two runs ----------------------------------------------------------------------------------------------------------
def _start(mesh: Mesh) -> list:
    lines = ['*NODE, NSET=ALL'] + [f'{n + 1},{_num(x)},{_num(y)},{_num(z)}' for n, (x, y, z) in enumerate(mesh.nodes.tolist())]
    return lines + ['*ELEMENT, TYPE=C3D10, ELSET=PART'] + [','.join(map(str, [e + 1, *row])) for e, row in enumerate((mesh.tets + 1).tolist())]


def _go(folder: Path, command: list, lines: list):
    for old in folder.glob('job.*'):
        old.unlink()
    (folder / 'job.inp').write_text('\n'.join(lines) + '\n', encoding='ascii')
    done = _run([*command, 'job'], folder, TIME_LIMIT, 'CalculiX')
    said = [line.strip(' *') for line in done.stdout.splitlines() if '*ERROR' in line]
    return said[0] if said else f'it stopped with code {done.returncode}'


def _put_on(mesh: Mesh, heat: Heat) -> dict:
    """The heat on the nodes and faces of this mesh, and the lines that give it to CalculiX. In N, mm, s: a conductivity in W/mK keeps its number, 1 W is
    1000 and 1 W/m2K is 0.001."""
    model, count = heat.model, len(mesh.nodes)
    fixed = np.full(count, np.nan)
    for place, celsius in heat.held:
        fixed[np.unique(mesh.faces[model._faces_at(mesh, place)])] = celsius
    power = np.zeros(count)
    for place, watts in heat.powers:
        faces = mesh.faces[model._faces_at(mesh, place)]
        share = _face_shares(mesh.nodes, faces)
        np.add.at(power, faces.ravel(), (share / share.sum() * watts * MM).ravel())
    film, warmth = np.zeros(len(mesh.faces)), np.zeros(len(mesh.faces))      # two coolings on one face add up
    for place, h, ambient in heat.films:
        chosen = slice(None) if place is None else model._faces_at(mesh, place)
        film[chosen] += h / MM
        warmth[chosen] += h / MM * ambient
    held, lines = np.nonzero(~np.isnan(fixed))[0], []
    if len(held):
        lines += ['*BOUNDARY'] + [f'{n + 1},11,11,{_num(fixed[n])}' for n in held]
    put = np.nonzero(power)[0]
    if len(put):
        lines += ['*CFLUX'] + [f'{n + 1},11,{_num(power[n])}' for n in put]
    cooled = np.nonzero(film)[0]
    if len(cooled):
        element, side = _sides(mesh)
        lines += ['*FILM'] + [f'{element[f] + 1},F{side[f] + 1},{_num(warmth[f] / film[f])},{_num(film[f])}' for f in cooled]
    return {'fixed': fixed, 'held': held, 'power': power, 'film': film, 'warmth': warmth, 'lines': lines, 'share': _face_shares(mesh.nodes, mesh.faces)}


def _temperatures(folder: Path, command: list, mesh: Mesh, heat: Heat) -> dict:
    """Steady temperatures (C) at the nodes."""
    count, put = len(mesh.nodes), _put_on(mesh, heat)
    fixed, held, power, film, warmth, share = (put[key] for key in ('fixed', 'held', 'power', 'film', 'warmth', 'share'))
    if not len(held) and not film.any():
        raise Unsupported('Hold a face at a temperature or add cooling to the air: without one the heat has nowhere to go.')
    lines = _start(mesh) + ['*MATERIAL, NAME=M', '*CONDUCTIVITY', _num(heat.material.conductivity), '*SOLID SECTION, ELSET=PART, MATERIAL=M']
    if len(held):
        lines += ['*NSET, NSET=WARM'] + [str(n + 1) for n in held]
    lines += ['*INITIAL CONDITIONS, TYPE=TEMPERATURE', f'ALL,{_num(np.nanmean(fixed) if len(held) else (warmth.sum() / film.sum()))}']
    lines += ['*STEP', '*HEAT TRANSFER, STEADY STATE, SOLVER=SPOOLES', *put['lines']]
    lines += ['*NODE FILE', 'NT'] + (['*NODE PRINT, NSET=WARM', 'RFL'] if len(held) else []) + ['*END STEP']
    problem = _go(folder, command, lines)
    fields = _fields(folder / 'job.frd', count, {'NDTEMP': 1})['NDTEMP']
    if not fields or not np.all(np.isfinite(fields[-1])):
        raise ValueError(f'CalculiX could not find the temperatures: {problem}.')
    temperature = fields[-1][:, 0]
    # the heat that leaves by the air is worked out here from the temperatures, apart from the solver's own flows, so the balance is a true check
    to_air = film * (share * temperature[mesh.faces]).sum(axis=1) - warmth * share.sum(axis=1)
    flows = np.zeros(count)
    if len(held):
        printed = _printed(folder / 'job.dat', count, 1)
        if not printed:
            raise ValueError('CalculiX did not write the heat through the held faces. Nothing is shown.')
        flows[held] = printed[-1][held, 0]
    return {'temperature': temperature, 'power': power, 'to_air': to_air, 'flows': flows, 'held': held, 'air_share': film[:, None] * share * temperature[mesh.faces] - warmth[:, None] * share}


def _stresses(folder: Path, command: list, mesh: Mesh, held, force, material, expansion: float, temperature, reference: float) -> dict:
    """Movement and stress: from heat alone, then with the loads on as well."""
    count, loaded = len(mesh.nodes), bool(np.any(force))
    any_held = np.nonzero(held.any(axis=1))[0]
    lines = _start(mesh) + ['*MATERIAL, NAME=M', '*ELASTIC', f'{_num(material.youngs / 1e6)},{_num(material.poisson)}', f'*EXPANSION, ZERO={_num(reference)}', _num(expansion),
                            '*SOLID SECTION, ELSET=PART, MATERIAL=M', '*INITIAL CONDITIONS, TYPE=TEMPERATURE', f'ALL,{_num(reference)}']
    lines += ['*NSET, NSET=HELD'] + [str(n + 1) for n in any_held] + ['*BOUNDARY'] + [f'{n + 1},{axis + 1},{axis + 1}' for n in any_held for axis in range(3) if held[n, axis]]
    wanted = ['*NODE FILE', 'U', '*EL FILE', 'S', '*NODE PRINT, NSET=HELD', 'RF', '*END STEP']
    lines += ['*STEP', '*STATIC, SOLVER=SPOOLES', '*TEMPERATURE'] + [f'{n + 1},{_num(value)}' for n, value in enumerate(temperature.tolist())] + wanted
    if loaded:
        lines += ['*STEP', '*STATIC, SOLVER=SPOOLES', '*CLOAD'] + [f'{n + 1},{axis + 1},{_num(force[n, axis])}' for n in np.nonzero(np.abs(force).sum(axis=1))[0] for axis in range(3) if force[n, axis]] + wanted
    problem = _go(folder, command, lines)
    fields, printed, steps = _fields(folder / 'job.frd', count, {'DISP': 3, 'STRESS': 6}), _printed(folder / 'job.dat', count, 3), 2 if loaded else 1
    if any(len(part) != steps or not all(np.all(np.isfinite(one)) for one in part) for part in (fields['DISP'], fields['STRESS'], printed)):
        raise ValueError(f'CalculiX could not solve this part: {problem}.')
    warm = np.where(held, printed[0], 0.0)
    both = np.where(held, printed[-1] - (force if loaded else 0.0), 0.0)      # CalculiX prints the force inside the part: what is applied there comes off
    # the supports against heat alone must add up to nothing, seen against the force that would stop a block this big from expanding; the rest must carry the loads
    stop = material.youngs / 1e6 * abs(expansion) * float(np.abs(temperature - reference).max()) * float(_weights(mesh.nodes, mesh.tets).sum()) ** (2 / 3)
    outside = force.sum(axis=0)
    for off, limit in ((warm.sum(axis=0), BALANCE * stop), ((both - warm).sum(axis=0) + outside, BALANCE * float(np.linalg.norm(force, axis=1).sum()) + 1e-6 * stop)):
        if not np.linalg.norm(off) <= limit + 1e-6:
            raise ValueError(f'CalculiX gave a wrong answer: the supports and the loads differ by {np.linalg.norm(off):.4g} N, more than {limit:.4g} N. Nothing is shown. Run it again.')
    return {'moves': fields['DISP'][-1], 'stress': fields['STRESS'][-1], 'heat_stress': fields['STRESS'][0], 'reaction': both.sum(axis=0), 'applied': outside, 'stop': stop,
            'off': float(np.linalg.norm(both.sum(axis=0) + outside)), 'pull': float(np.linalg.norm(both, axis=1).sum())}


def _sides(mesh: Mesh):
    """(tetrahedron, which of its four faces) of every outside face, as CalculiX counts them."""
    every = np.sort(np.concatenate([mesh.tets[:, list(face[:3])] for face in FACES]), axis=1)
    count = len(mesh.nodes)
    key = lambda rows: rows[:, 0] * count ** 2 + rows[:, 1] * count + rows[:, 2]
    keys = key(every.astype(np.int64))
    order = np.argsort(keys)
    at = order[np.searchsorted(keys[order], key(np.sort(mesh.faces[:, :3], axis=1).astype(np.int64)))]
    return at % len(mesh.tets), at // len(mesh.tets)


def _fields(path: Path, count: int, wanted: dict) -> dict:
    """Every time a field was written, in order: name -> [(n, width), ...]."""
    out, current, width = {name: [] for name in wanted}, None, 0
    if path.is_file():
        with open(path, encoding='utf-8', errors='replace') as stream:
            for line in stream:
                head = line[:3]
                if head == ' -4':
                    name = line.split()[1]
                    current, width = None, wanted.get(name, 0)
                    if width:
                        current = np.full((count, width), np.nan)
                        out[name].append(current)
                elif head == ' -1' and current is not None:
                    current[int(line[3:13]) - 1] = [float(line[at:at + 12]) for at in range(13, 13 + 12 * width, 12)]
                elif head == ' -3':
                    current = None
    return out


def _printed(path: Path, count: int, width: int) -> list:
    """The tables of *NODE PRINT, in order: node number and `width` values."""
    out = []
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []:
        row = line.split()
        if 'for set' in line:
            out.append(np.zeros((count, width)))
        elif out and len(row) == width + 1 and row[0].isdigit():
            out[-1][int(row[0]) - 1] = [float(value) for value in row[1:]]
    return out


# ---- the answer ------------------------------------------------------------------------------------------------------------
def _heat_balance(warm: dict, conductivity: float, mesh: Mesh):
    """(W put in, W out through held faces, W to the air). What goes in must come out, or nothing is shown."""
    held = warm['held']
    flow, into, air = 0.0, float(warm['power'].sum()), float(warm['to_air'].sum())
    if len(held):      # CalculiX prints the heat a held node conducts into the part: what is put in there and what the air takes there are apart from it
        cooled = np.bincount(mesh.faces.ravel(), warm['air_share'].ravel(), len(mesh.nodes))
        flow = float((warm['power'] - cooled - warm['flows'])[held].sum())
    scale = float(np.abs(warm['power']).sum() + np.abs(warm['to_air']).sum() + np.abs(warm['flows']).sum())
    floor = 1e-6 * conductivity * float(np.ptp(mesh.nodes, axis=0).max()) * max(1.0, float(np.abs(warm['temperature']).max()))
    if not abs(into - air - flow) <= BALANCE * scale + floor:
        raise ValueError(f'CalculiX gave a wrong answer: {into / MM:.4g} W goes in and {(air + flow) / MM:.4g} W comes out. Nothing is shown. Run it again.')
    return into / MM, float(flow) / MM, air / MM


def _result(heat: Heat, runs, reference, material, solver, gravity) -> ThermalStressResult:
    from scipy.spatial import cKDTree
    notes, reach, rows = list(heat.model.notes), AWAY * runs[0][0].size, []
    for mesh, held, warm, run in runs:
        t, stress = warm['temperature'], _von_mises(run['stress'])
        far = cKDTree(mesh.nodes[held.any(axis=1)]).query(mesh.nodes)[0] > reach
        rows.append({'span': float(np.abs(t - reference).max()), 'move': float(np.linalg.norm(run['moves'], axis=1).max()), 'stress': float(stress.max()), 'away': float(stress[far].max()) if far.any() else None,
                     'balance': _heat_balance(warm, heat.material.conductivity, mesh)})
    mesh, held, warm, run = runs[-1]
    before, after = rows
    t, stress, moved = warm['temperature'], _von_mises(run['stress']), np.linalg.norm(run['moves'], axis=1)
    from_heat, from_loads = _von_mises(run['heat_stress']), _von_mises(run['stress'] - run['heat_stress'])
    peak, most_moved, hot, cold = int(stress.argmax()), int(moved.argmax()), int(t.argmax()), int(t.argmin())
    at_support = bool(held[peak].any())
    least = NOTHING * material.youngs / 1e6 * abs(heat.material.expansion) * after['span']
    change = lambda key, floor=0.0: None if before[key] is None or after[key] is None or max(before[key], after[key]) <= floor else (after[key] - before[key]) / max(after[key], 1e-30)
    changes = {'temperature': change('span', 1e-6), 'movement': change('move', 1e-12), 'stress': change('stress', least), 'away': change('away', least)}
    if at_support and stress[peak] > least:
        notes.insert(0, 'The peak stress is at a support. A support here is perfectly stiff and does not let the part expand at all, so it makes thermal stress too high, and at its edge there is no true value. '
                     'Read the stress away from the supports, or hold only the directions the real fixing holds.')
    loose = [name for name, key in (('temperature', 'temperature'), ('movement', 'movement'), ('peak stress', 'stress'), ('stress away from the supports', 'away')) if changes[key] is not None and abs(changes[key]) > SETTLED]
    if loose:
        notes.insert(0, f'Not settled: the {" and the ".join(loose)} changed by more than {SETTLED * 100:.0f} % between the two meshes.' + ('' if at_support and loose == ['peak stress'] else ' Give a smaller element size.'))
    limit = heat.material.limit
    if limit is not None and t[hot] > limit:
        notes.insert(0, f'{material.name} is only good up to {limit:g} °C in the material library, and the part reaches {t[hot]:.0f} °C: its values do not hold there.')
    notes.append(f'{material.name}: expansion {heat.material.expansion * 1e6:g} µm/mK, conductivity {heat.material.conductivity:g} W/mK. These and the stiffness are the library\'s values and do not change with temperature here.')
    if limit is None:
        notes.append('The material library gives no highest temperature for this material, so that is not checked.')
    if not material.yield_strength:
        notes.append(f'{material.name} has no yield strength in the material library, so there is no safety factor.')
    elif stress[peak] * 1e6 > material.yield_strength:
        notes.append('Above the yield strength the part yields and the stress stops growing like this: the stress shown there is too high.')
    if mesh.straightened:
        notes.append(f'{mesh.straightened} elements at tight curves have straight sides.')
    if len(mesh.tets) < 1.3 * len(runs[0][0].tets):
        notes.append('The second mesh is hardly finer than the first, so the changes between them say little.')
    notes.append('Steady state: no heating up over time, no radiation, no contact.')
    place = lambda node: (mesh.nodes[node] / MM).tolist()
    levels = [{'size_m': m.size / MM, 'elements': len(m.tets), 'max_von_mises': row['stress'] * 1e6, 'away': None if row['away'] is None else row['away'] * 1e6, 'max_displacement': row['move'] / MM}
              for (m, *_), row in zip(runs, rows)]
    into, fixed, air = after['balance']
    return ThermalStressResult(reference, float(t[hot]), place(hot), float(t[cold]), place(cold), into, fixed, air, float(moved[most_moved]) / MM, place(most_moved), float(stress[peak]) * 1e6, place(peak),
                               float(from_heat[peak]) * 1e6, float(from_loads[peak]) * 1e6, float(from_heat.max()) * 1e6, float(from_loads.max()) * 1e6, None if after['away'] is None else after['away'] * 1e6,
                               at_support, material.yield_strength / (float(stress[peak]) * 1e6) if material.yield_strength and stress[peak] > least else None, changes, levels, run['reaction'].tolist(),
                               run['applied'].tolist(), run['pull'], solver, mesh, t, stress * 1e6, run['stress'] * 1e6, run['moves'] / MM, notes)
