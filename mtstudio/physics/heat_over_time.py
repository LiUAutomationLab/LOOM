"""How one solid part warms up or cools down over time, by CalculiX on the fitted mesh (fitted_fea), with the same heat as thermal_stress.

    heat = Heat(FittedModel(...), HeatMaterial(k, 0.0))      # heat.temperature(...), heat.power(...), heat.air(...)
    result = solve(heat, density, specific_heat, duration=600.0, start=20.0, follow=[[x, y, z]])

The whole part is at the start temperature, then all the heat is there at once and stays the same. Time goes in steps that are short at first and longer later.
Three runs, side by side: the first mesh, the first mesh with steps half as long, and a finer mesh with those short steps, which is the one shown. One thread each.
CalculiX steps backwards in time (implicit Euler), which cannot run away but smears a little: that is what the half steps measure.

Checked before anything is shown: the heat that went in less what came out is the heat stored. Checked and said: temperatures no part could have (a known
fault when a step is too short for the size of the elements). They are shown as they came, never cut off.

What it is not: no radiation, no contact, one material, nothing that changes with temperature, and no stress.
"""
from __future__ import annotations

import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from mtstudio.physics.fitted_fea import AROUND, EDGES, MM, REFINE, SETTLED, Mesh, Unsupported, _num, _weights, programs
from mtstudio.physics.thermal_stress import Heat, _fields, _go, _printed, _put_on, _start, _temperatures

FRAMES = 40               # moments kept
SPLIT = (2, 4)            # steps between two moments: at first, and half as long
MAX_FIRST, MAX_ELEMENTS = 8000, 22000
ROUGH = 1.25              # temperatures need fewer elements than stress: this much larger than Solid stress starts with
STEPS = 0.02              # the steps are short enough when halving them moves nothing by more than this share of the temperature difference
STORED = 0.01             # heat in, less heat out, against heat stored
OUTSIDE = 1e-3            # of the temperature difference: further than this outside what is possible is reported


@dataclass
class HeatOverTimeResult:
    start: float
    duration: float
    times: list                          # s, from 0
    hottest: list                        # C, wherever it is at that moment
    coldest: list
    follow: list                         # [{'at', 'values'}] the points asked for
    hottest_at: list                     # m, at the end
    coldest_at: list
    steady: dict | None                  # {'hottest', 'coldest', 'follow': []}, or None: the heat has nowhere to go
    heat_in: float                       # J, by the heat put in
    from_held: float                     # J, in through faces held at a temperature
    to_air: float                        # J
    stored: float                        # J
    difference: float                    # K, the temperature difference that changes are measured against
    step_change: float                   # the most any curve moved with steps half as long, a share of the difference
    mesh_change: float                   # and on the finer mesh
    outside: float                       # K beyond what is possible, 0 when none
    steps: int
    levels: list
    solver: str
    mesh: Mesh
    frames: np.ndarray                   # (moments, nodes) C
    notes: list = field(default_factory=list)

    @property
    def steps_settled(self) -> bool:
        return self.step_change <= STEPS

    @property
    def mesh_settled(self) -> bool:
        return self.mesh_change <= SETTLED

    @property
    def nodes(self) -> np.ndarray:
        return self.mesh.nodes / MM

    @property
    def size(self) -> float:
        return self.mesh.size / MM

    @property
    def elements(self) -> int:
        return len(self.mesh.tets)


def solve(heat: Heat, density: float, specific_heat: float, duration: float, start: float = 20.0, follow=()) -> HeatOverTimeResult:
    model = heat.model
    if len(model.solids) != 1:
        raise Unsupported(f'Heat over time takes one solid part; this model has {len(model.solids)}. Open the part on its own.')
    if not (heat.held or heat.powers or heat.films):
        raise Unsupported('Nothing warms or cools the part: hold a face at a temperature, add heat, or cool it by the air.')
    if not duration > 0:
        raise Unsupported('The time must be longer than nothing.')
    found, points = programs(), [np.asarray(at, dtype=float) * MM for at in follow]
    spread = heat.material.conductivity / (density * specific_heat) * MM ** 2      # mm2/s
    capacity = density * specific_heat * 1e-6                                       # N/mm2K
    with tempfile.TemporaryDirectory(prefix='mt-heat-time-', ignore_cleanup_errors=True) as name:
        folder = Path(name)
        model._write_solid(folder)
        coarse = model._mesh(folder, found['gmsh'], model.size * (1.0 if model.given else ROUGH), AROUND[0], MAX_FIRST)
        fine = model._mesh(folder, found['gmsh'], coarse.size / REFINE, AROUND[1], MAX_ELEMENTS)
        times = _moments(duration, fine.size ** 2 / (20 * spread))
        kinds = ((coarse, SPLIT[0]), (coarse, SPLIT[1]), (fine, SPLIT[1]))
        for number in range(len(kinds)):
            (folder / str(number)).mkdir()
        with ThreadPoolExecutor(len(kinds)) as side_by_side:
            runs = list(side_by_side.map(lambda job: _run_time(folder / str(job[0]), found['ccx'], job[1][0], heat, capacity, times, job[1][1], start, points), enumerate(kinds)))
        steady = _temperatures(folder, found['ccx'], fine, heat)['temperature'] if heat.held or heat.films else None
    return _result(heat, runs, coarse, fine, times, start, duration, points, steady, found['name'])


def _moments(duration: float, shortest: float) -> np.ndarray:
    """The moments kept, close together at first. The first steps are kept from being much shorter than the elements can follow, where that is possible."""
    power = np.clip(np.log(max(duration / (SPLIT[1] * shortest), 1.0)) / np.log(FRAMES), 1.3, 2.0)
    return duration * (np.arange(FRAMES + 1) / FRAMES) ** power


def _run_time(folder: Path, command: list, mesh: Mesh, heat: Heat, capacity: float, times: np.ndarray, split: int, start: float, points: list) -> dict:
    count, put = len(mesh.nodes), _put_on(mesh, heat)
    held, share = put['held'], put['share']
    lines = _start(mesh) + ['*MATERIAL, NAME=M', '*CONDUCTIVITY', _num(heat.material.conductivity), '*DENSITY', '1.', '*SPECIFIC HEAT', _num(capacity), '*SOLID SECTION, ELSET=PART, MATERIAL=M']
    if len(held):
        lines += ['*NSET, NSET=WARM'] + [str(n + 1) for n in held]
    lines += ['*INITIAL CONDITIONS, TYPE=TEMPERATURE', f'ALL,{_num(start)}']
    gaps = np.diff(times)
    for number, gap in enumerate(gaps):
        lines += ['*STEP, AMPLITUDE=STEP, INC=1000', '*HEAT TRANSFER, DIRECT, SOLVER=ITERATIVE SCALING', f'{_num(gap / split)},{_num(gap)}']
        if number == 0:
            lines += put['lines']
        lines += ['*NODE FILE', 'NT'] + (['*NODE PRINT, NSET=WARM', 'RFL'] if len(held) else []) + ['*END STEP']
    problem = _go(folder, command, lines)
    fields, steps = _fields(folder / 'job.frd', count, {'NDTEMP': 1})['NDTEMP'], len(gaps) * split
    if len(fields) != steps or not all(np.all(np.isfinite(one)) for one in fields):
        raise ValueError(f'CalculiX could not follow the heat over time: {problem}.')
    t, dt = np.stack([one[:, 0] for one in fields]), np.repeat(gaps / split, split)
    # the heat balance, worked out here from the temperatures: what the steps let in and out against what the part holds at the end
    film, warmth = put['film'], put['warmth']
    air = np.bincount(mesh.faces.ravel(), (film[:, None] * share).ravel(), count), np.bincount(mesh.faces.ravel(), (warmth[:, None] * share).ravel(), count)
    flows = t * air[0] - air[1]                                      # to the air, node by node
    to_air, into = float((flows.sum(axis=1) * dt).sum()), float(put['power'].sum() * dt.sum())
    from_held = 0.0
    if len(held):
        printed = _printed(folder / 'job.dat', count, 1)
        if len(printed) != steps:
            raise ValueError('CalculiX did not write the heat through the held faces. Nothing is shown.')
        # CalculiX prints the heat a held node conducts into the part. Two things come on top: the heat that warms the share of the part the held nodes stand for,
        # and the heat of the first instant, because CalculiX has the held nodes at their temperature before the first step.
        from_held = float(sum((one[held, 0].sum() - put['power'][held].sum() + flow[held].sum()) * gap for one, flow, gap in zip(printed, flows, dt)))
        jump, free = np.zeros(count), np.ones(count, dtype=bool)
        jump[held], free[held] = t[0][held] - start, False
        from_held += capacity * float(_content(mesh, t[-1] - start)[held].sum() + _content(mesh, jump)[free].sum())
    stored = capacity * float((_weights(mesh.nodes, mesh.tets) * (t[-1] - start)[mesh.tets]).sum())
    return {'t': np.vstack([np.full(count, start), t[split - 1::split]]), 'into': into / MM, 'from_held': from_held / MM, 'to_air': to_air / MM, 'stored': stored / MM,
            'low': float(t.min()), 'high': float(t.max()), 'follow': [_at_point(mesh, t[split - 1::split], point) for point in points], 'put': put}


def _content(mesh: Mesh, t: np.ndarray) -> np.ndarray:
    """(n,) the integral of each node's shape function times the temperature over the part, mm3 K, by the four points CalculiX itself uses for the heat capacity."""
    corner = mesh.nodes[mesh.tets[:, :4]]
    volume, out = np.abs(np.linalg.det(corner[:, 1:] - corner[:, :1])) / 6, np.zeros(mesh.tets.shape)
    for one in range(4):
        at = np.full(4, 0.1381966011250105)
        at[one] = 0.5854101966249685
        shape = _shape(at)
        out += (volume / 4 * (t[mesh.tets] @ shape))[:, None] * shape
    return np.bincount(mesh.tets.ravel(), out.ravel(), len(mesh.nodes))


def _shape(a: np.ndarray) -> np.ndarray:
    """The ten shape functions of a tetrahedron at the corner shares a."""
    out = np.zeros(10)
    out[:4] = a * (2 * a - 1)
    for one, two, mid in EDGES:
        out[mid] = 4 * a[one] * a[two]
    return out


def _at_point(mesh: Mesh, t: np.ndarray, point: np.ndarray) -> np.ndarray:
    """The temperature at any point of the part, from the element it is in (or nearest to)."""
    near = np.argsort(np.linalg.norm(mesh.nodes - point, axis=1))[:12]
    rows = np.nonzero(np.isin(mesh.tets, near).any(axis=1))[0]
    corner = mesh.nodes[mesh.tets[rows, :4]]
    part = np.linalg.solve(np.swapaxes(corner[:, 1:] - corner[:, :1], 1, 2), (point - corner[:, 0])[:, :, None])[:, :, 0]
    part = np.column_stack([1 - part.sum(axis=1), part])
    best = int(part.min(axis=1).argmax())
    a = np.clip(part[best], 0, None)
    a /= a.sum()
    return t[:, mesh.tets[rows[best]]] @ _shape(a)


def _result(heat: Heat, runs, coarse: Mesh, fine: Mesh, times, start, duration, points, steady, solver) -> HeatOverTimeResult:
    shown, notes = runs[-1], list(heat.model.notes)
    given = [start, *[value for _, value in heat.held], *[value for *_, value in heat.films]]
    difference = max(max(given) - min(given), max(run['high'] for run in runs) - min(run['low'] for run in runs), 1e-9)
    curves = lambda run: np.stack([run['t'].max(axis=1), run['t'].min(axis=1), *[np.concatenate([[start], values]) for values in run['follow']]])
    first, halved, mine = (curves(run) for run in runs)
    step_change, mesh_change = float(np.abs(halved - first).max()) / difference, float(np.abs(mine - halved).max()) / difference
    into, from_held, to_air, stored = (shown[key] for key in ('into', 'from_held', 'to_air', 'stored'))
    moved = max(abs(into) + abs(from_held) + abs(to_air), abs(stored))
    if not abs(into + from_held - to_air - stored) <= STORED * moved + 1e-9:
        raise ValueError(f'CalculiX gave a wrong answer: {into + from_held - to_air:.4g} J went in and stayed, and the part holds {stored:.4g} J. Nothing is shown. Give a smaller element size, or a longer time.')
    # heat put in can push above every given temperature, heat taken out below: the other side stays a limit
    powers = [watts for _, watts in heat.powers]
    over = 0.0 if any(watts > 0 for watts in powers) else shown['high'] - max(given)
    under = 0.0 if any(watts < 0 for watts in powers) else min(given) - shown['low']
    outside = max(over, under, 0.0)
    outside = outside if outside > OUTSIDE * difference else 0.0
    if outside:
        notes.insert(0, f'Some temperatures are {outside:.2g} °C {"above" if over >= under else "below"} anything this part could have. That is a fault of the calculation, near a sudden change at the start: the steps are too short '
                     'for the size of the elements. The numbers are shown as they came. Give a smaller element size, or a longer time.')
    if mesh_change > SETTLED:
        notes.insert(0, f'Not settled: a temperature changed by {mesh_change * 100:.0f} % of the temperature difference between the two meshes (more than {SETTLED * 100:.0f} %). Give a smaller element size.')
    if step_change > STEPS:
        notes.insert(0, f'The time steps are too long: with steps half as long a temperature changed by {step_change * 100:.1f} % of the temperature difference (more than {STEPS * 100:.0f} %). Give a shorter time.')
    limit, hottest = heat.material.limit, mine[0]
    name = heat.model.rows[heat.model.solids[0][1]]['material'].name
    if limit is not None and hottest.max() > limit:
        notes.insert(0, f'{name} is only good up to {limit:g} °C in the material library, and the part reaches {hottest.max():.0f} °C: its values do not hold there.')
    if heat.films:
        notes.append('How well the air cools (h) is your own estimate. The times depend on it directly: with half the h, cooling by the air takes about twice as long.')
    if steady is None:
        notes.append('The heat has nowhere to go, so the part never settles: it keeps getting warmer (or colder).')
    if len(fine.tets) < 1.3 * len(coarse.tets):
        notes.append('The second mesh is hardly finer than the first, so the change between them says little.')
    if fine.straightened:
        notes.append(f'{fine.straightened} elements at tight curves have straight sides.')
    notes.append('Everything starts at once and stays the same. No radiation and no contact, and the material does not change with temperature.')
    last = shown['t'][-1]
    place = lambda node: (fine.nodes[node] / MM).tolist()
    settled = None if steady is None else {'hottest': float(steady.max()), 'coldest': float(steady.min()), 'follow': [float(_at_point(fine, steady[None], point)[0]) for point in points]}
    return HeatOverTimeResult(start, duration, times.tolist(), mine[0].tolist(), mine[1].tolist(), [{'at': (point / MM).tolist(), 'values': values.tolist()} for point, values in zip(points, mine[2:])],
                              place(int(last.argmax())), place(int(last.argmin())), settled, into, from_held, to_air, stored, difference, step_change, mesh_change, outside, FRAMES * SPLIT[1],
                              [{'size_m': m.size / MM, 'elements': len(m.tets), 'steps': FRAMES * split} for m, split in ((coarse, SPLIT[0]), (coarse, SPLIT[1]), (fine, SPLIT[1]))], solver, fine, shown['t'], notes)
