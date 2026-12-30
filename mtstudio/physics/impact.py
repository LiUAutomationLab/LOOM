"""Impact of elastic bodies of ten-node tetrahedra, solved by OpenCourant (explicit, double precision).

OpenCourant is AGPL. It is a separate program in its own folder, never part of this repository, and gets its environment only for the runs started here.

What the tests showed (tools/impact_benchmarks.py):
- Ten-node tetrahedra in their standard form. Four-node ones were 11 % too stiff in bending, and the faster ten-node form 5 % off on a ball.
- The floor is a block held at every node, with a penalty contact. The program's own rigid wall stops nodes dead and lost 21 % of the energy of a flat landing.
- No bulk viscosity: its loss would hide in the internal energy.
- The program keeps speeds half a step behind forces. Read together, a hard flat landing looks 1.3 % off in momentum; with the impulse taken half a step back it is 0.05 % (balance()).
- The answer is the same to the last printed digit on 1, 4 and 8 threads.

Units: mm, Mg (t), s, N, MPa, mJ.
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from mtstudio.physics.fitted_fea import EDGES, FACES, MissingProgram, _weights

GAP_SHARE = 0.1      # the contact begins this share of the element size at the contact apart (gap())
GAP_MOST = 0.02      # and never more than this share of the smallest side of the part
VISCOSITY = (1e-20, 1e-20)      # bulk viscosity off
COURANT = 0.9        # share of the largest stable step, where the program chooses it
HELD = 0.6           # share of the step that would add 1 % of mass (held_step)
LIGHT = 0.2          # % of the part's own mass that holding the step may add (tried)
ENERGY, MOMENTUM, ADDED, HOURGLASS = 2.0, 1.0, 1.0, 1.0      # %: a run outside one of these gives no result
PARTS = [('extlib', 'hm_reader', 'win64'), ('extlib', 'h3d', 'lib', 'win64'), ('extlib', 'intelOneAPI_runtime', 'win64')]
INSTALL = 'Impact needs OpenCourant on this computer (a separate, free program, opencourant.org). Unpack it in a folder named opencourant-… beside the LOOM folder, or set MT_OPENCOURANT to its folder (see the user guide).'


def home() -> Path | None:
    """The folder of OpenCourant: MT_OPENCOURANT, or opencourant-*/OpenCourant beside this repository, the newest first."""
    given = os.environ.get('MT_OPENCOURANT')
    beside = sorted(Path(__file__).resolve().parents[2].parent.glob('opencourant*'), reverse=True)
    for folder in [Path(given)] if given else [place for one in beside for place in (one / 'OpenCourant', one)]:
        if (folder / 'exec' / 'engine_win64.exe').is_file() and (folder / 'exec' / 'starter_win64.exe').is_file():
            return folder
    return None


def program() -> Path:
    found = home()
    if found is None:
        raise MissingProgram(INSTALL)
    return found


def gap(size: float, least_side: float) -> float:
    """How far apart the penalty contact begins, mm, from the element size at the contact and the smallest side of the part. The rule was set on the bar, the ball and the beam of the
    benchmarks and then checked on other cases. Too short a gap makes the contact spring steepen like a wall when it is pressed: speed is lost to ringing."""
    return min(GAP_SHARE * size, GAP_MOST * least_side)


def threads(elements: int) -> int:
    return min(8 if elements > 20000 else 4, max(1, (os.cpu_count() or 2) // 2))


num = lambda *v: ''.join(f'{x:20.12g}' for x in v)
whole = lambda *v: ''.join(f'{x:10d}' for x in v)
rows = lambda ids: [whole(*ids[k:k + 10]) for k in range(0, len(ids), 10)]


def write(folder: Path, nodes, solids: list, hold: dict, strike, struck, start: float, watch=(), gauge=()):
    """The model. solids: [{'tets', 'density', 'young', 'nu', 'speed': (3,) or None, 'spin': (rate (3,), about (3,)) or None}], one after the other in the element numbers. hold: {node: axes}.
    strike: the nodes of one side of the contact; struck: the corner and middle nodes of the faces of the other, (n, 6). start: the gap."""
    lines = ['#RADIOSS STARTER', '/BEGIN', 'job', whole(2022, 0), *[f"{'Mg':>20}{'mm':>20}{'s':>20}"] * 2]
    used = np.unique(np.concatenate([part['tets'].ravel() for part in solids]))
    lines += ['/NODE'] + [whole(n + 1) + num(*nodes[n]) for n in used.tolist()]
    first = 0
    for i, part in enumerate(solids, 1):
        lines += [f'/TETRA10/{i}']
        for e, row in enumerate(part['tets'].tolist(), first + 1):
            lines += [whole(e), whole(*(n + 1 for n in row))]
        first += len(part['tets'])
        lines += [f'/PART/{i}', f'part{i}', whole(1, i, 0), f'/MAT/LAW1/{i}', f'mat{i}', num(part['density']), num(part['young'], part['nu'])]
    lines += ['/PROP/TYPE14/1', 'solid', whole(0, 0) + ' ' * 10 + whole(0, 0, 0, 0, 0) + num(0), num(*VISCOSITY, 0, 0, 0), num(0, 0, 0, 0, 0)]
    codes: dict = {}
    for n, axes in hold.items():
        codes.setdefault(tuple(sorted(axes)), []).append(n + 1)
    for number, (code, mine) in enumerate(sorted(codes.items()), 100):
        lines += [f'/GRNOD/NODE/{number}', 'held', *rows(sorted(mine)), f'/BCS/{number}', 'held', '   ' + ''.join('1' if a in code else '0' for a in range(3)) + ' 000' + whole(0, number)]
    for number, part in enumerate(solids, 200):
        if part.get('speed') is None:
            continue
        mine = np.unique(part['tets'])
        if part.get('spin') is not None:
            speed = part['speed'] + np.cross(part['spin'][0], nodes[mine] - part['spin'][1])
            lines += [f'/INIVEL/NODE/{number}', 'start']
            for n, v in zip(mine.tolist(), speed.tolist()):
                lines += [whole(n + 1, 0) + num(*v), ' ' * 20 + num(0, 0, 0)]
        else:
            lines += [f'/GRNOD/PART/{number}', 'start', whole(number - 199), f'/INIVEL/TRA/{number}', 'start', num(*part['speed']) + whole(number, 0)]
    lines += ['/GRNOD/NODE/50', 'striker', *rows([n + 1 for n in sorted(strike)]), '/SURF/SEG/51', 'struck']
    count = 0
    for a, b, c, ab, bc, ca in (np.asarray(struck) + 1).tolist():
        for tri in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)):
            count += 1
            lines += [whole(count, *tri, 0)]
    lines += ['/INTER/TYPE7/1', 'contact', whole(50, 51, 4, 0, 0) + ' ' * 10 + whole(0, 0, 0, 0), num(0, 0, 0), num(0, 0, 0, 0) + whole(0, 0), num(1, 0, start, 0, 0),
              ' ' * 30 + whole(0) + num(1e-20, 0, 0), whole(0, 0) + num(0) + whole(0, 0, 0) + num(0) + whole(0)]
    if len(watch):
        lines += ['/TH/NODE/1', 'watch', f"{'DZ':<10}"] + [whole(n + 1, 0) + 'watch' for n in watch]
    if len(gauge):
        lines += ['/TH/BRIC/2', 'gauge', f"{'SZ':<10}"] + [whole(e + 1) + 'gauge' for e in gauge]
    lines += ['/TH/INTER/3', 'push', f"{'DEF':<10}", whole(1), '/END']
    (folder / 'job_0000.rad').write_text('\n'.join(lines) + '\n', encoding='ascii')


class Run:
    """One calculation, in one or more stretches of time. go(until) carries on from where it was."""

    def __init__(self, folder: Path, count: int, limit: float, stop=None, tell=None):
        self.folder, self.count, self.limit, self.stop, self.tell = Path(folder), count, limit, stop, tell
        self.began, self.number, self.cycles, self.reached, self.step = time.monotonic(), 0, 0, 0.0, None      # step: s, held to by adding mass; none: the program's own
        self.home = program()
        self.env = {**os.environ, 'OPENCOURANT_PATH': str(self.home), 'RAD_CFG_PATH': str(self.home / 'hm_cfg_files'), 'KMP_STACKSIZE': '400m', 'OMP_NUM_THREADS': str(count),
                    'PATH': ';'.join([*(str(self.home.joinpath(*part)) for part in PARTS), os.environ.get('PATH', '')])}
        said = self._call('starter_win64.exe', '-i', 'job_0000.rad', '-np', '1')
        if not list(self.folder.glob('job_0000_*.rst')):
            wrong = [line.strip() for line in said.splitlines() if 'ERROR' in line]
            raise ValueError(f'OpenCourant did not take the model: {"; ".join(wrong[:3]) or "see its listing"}.')
        self.step, self.natural = held_step(self.folder), natural_step(self.folder)

    def _call(self, name, *arguments, until=None) -> str:
        listing = self.folder / f'{name}.txt'
        with listing.open('w', encoding='utf-8') as out:
            running = subprocess.Popen([str(self.home / 'exec' / name), *arguments], cwd=self.folder, env=self.env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            try:
                while True:
                    try:
                        running.wait(0.3)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    if self.stop is not None and self.stop.is_set():
                        raise InterruptedError('Stopped')
                    if time.monotonic() - self.began > self.limit:
                        raise ValueError(f'OpenCourant took longer than {self.limit / 60:.0f} minutes and was stopped. Give a larger element size.')
                    if until and self.tell:
                        at = re.findall(r'T=\s*([\d.E+-]+)', listing.read_text(errors='replace')[-600:])
                        self.tell(float(at[-1]) if at else 0.0, until)
            finally:
                if running.poll() is None:
                    running.kill()
                    running.wait()
        return listing.read_text(encoding='utf-8', errors='replace')

    def go(self, until: float, frame: float | None = None, every: float = 0.0) -> dict:
        """Carry on to this time, s. frame: s between the pictures of the movement. every: s between the numbers kept (0: every step, which the momentum check needs)."""
        self.number += 1
        lines = ['/VERS/2022', f'/RUN/job/{self.number}', f'{until:.9g}', *(['/DT/NODA/CST/0', f'{COURANT:g} {self.step:.6g}'] if self.step else ['/DT', f'{COURANT:g} 0']), '/TFILE', f'{max(every, 1e-15):.9g}', '/PRINT/-500']
        if frame:
            lines += ['/ANIM/DT', f'{self.reached:.9g} {frame:.9g}', '/ANIM/VECT/DISP']
        (self.folder / f'job_{self.number:04d}.rad').write_text('\n'.join(lines) + '\n', encoding='ascii')
        said = self._call('engine_win64.exe', '-i', f'job_{self.number:04d}.rad', '-nt', str(self.count), until=until)
        if 'NORMAL TERMINATION' not in said:
            wrong = [line.strip() for line in said.splitlines() if 'ERROR' in line]
            raise ValueError(f'OpenCourant broke off: {"; ".join(wrong[:3]) or "it gave no reason"}.')
        self.cycles, self.reached = self.cycles + int(re.search(r'NUMBER OF CYCLES\s*:\s*(\d+)', said).group(1)), until
        name = f'jobT{self.number:02d}'
        self._call('th_to_csv_win64.exe', name)
        with open(self.folder / f'{name}.csv', encoding='utf-8', errors='replace') as stream:
            names = [part.strip() for part in stream.readline().strip().strip('"').split('","')]
            text = stream.read()
        table = np.array(text.replace('\n', ',').strip(',').split(','), dtype=float).reshape(-1, len(names))
        at = lambda word: table[:, [k for k, name in enumerate(names) if name.startswith(word)]]
        push = at('push')
        return {'time': table[:, 0], 'kinetic': at('KINETIC')[:, 0], 'strain': at('INTERNAL')[:, 0], 'contact': at('ELASTIC CONTACT')[:, 0], 'hourglass': at('HOURGLASS')[:, 0],
                'momentum': np.stack([at(f'{axis}-MOMENTUM')[:, 0] for axis in 'XYZ'], 1), 'push': push[:, :3] + push[:, 3:6], 'added': np.abs(at('PERCENTAGE ADDED MASS')[:, 0]),
                'moved': at('watch'), 'stress': at('gauge')}


def joined(parts: list) -> dict:
    """The stretches of a run as one; the first number of a later stretch repeats the last of the one before."""
    out = {}
    for key in parts[0]:
        out[key] = np.concatenate([part[key] if n == 0 else part[key][1:] for n, part in enumerate(parts)])
    return out


def picture(path: Path, start=None):
    """(time, displacement of every node in the order of the model, mm) of one animation file. start: the nodes at the start, to be sure of the order. The file: big-endian; heading, counts, coordinates, facets, then named vectors at the nodes."""
    data, at = path.read_bytes(), 0

    def take(kind, count):
        nonlocal at
        out = np.frombuffer(data, kind, count, at)
        at += out.nbytes
        return out
    if take('>i4', 1)[0] != 0x542C:
        raise ValueError('OpenCourant wrote its pictures in a way this version of LOOM does not know.')
    moment = float(take('>f4', 1)[0])
    take('S81', 3)
    flags = take('>i4', 10)
    nodes, facets, parts, functions, on_facets, vectors, tensors, skews = take('>i4', 8).tolist()
    take('>i2', skews * 6)
    place = take('>f4', 3 * nodes).reshape(-1, 3)
    take('>i4', 4 * facets)
    take('i1', facets)
    take('>i4', parts)
    take('S50', parts)
    take('>i2', 3 * nodes)
    if functions + on_facets:
        take('S81', functions + on_facets)
        take('>f4', functions * nodes + on_facets * facets)
    names = [name.split(b'\0')[0].decode(errors='replace').strip().lower() for name in take('S81', vectors).tolist()]
    values = take('>f4', 3 * nodes * vectors).reshape(vectors, nodes, 3)
    which = next((n for n, name in enumerate(names) if name.startswith('disp')), None)
    if which is None:
        raise ValueError('OpenCourant wrote no displacements.')
    take('>f4', 6 * nodes * tensors)
    if flags[0]:
        take('>f4', facets + nodes)
    number = take('>i4', nodes) - 1 if flags[1] else np.arange(nodes)      # the program sorts the nodes its own way
    if len(np.unique(number)) != nodes or number.min() < 0 or number.max() >= nodes:
        raise ValueError('OpenCourant numbered the nodes of its pictures in a way this version of LOOM does not know.')
    moved, here = np.empty((nodes, 3)), np.empty((nodes, 3))
    moved[number], here[number] = values[which], place
    if start is not None and (nodes != len(start) or np.abs(here - moved - start).max() > 1e-4 * max(1.0, np.abs(start).max())):
        raise ValueError('OpenCourant wrote its pictures in another order than the model.')
    return moment, moved


def balance(out: dict, energy: float, momentum, share: float = 1.0) -> dict:
    """The checks every run gets, in % of what it started with (energy mJ, momentum (3,) as given at the start): energy lost and gained, momentum off, added mass, hourglass energy.
    share: the mass of everything in the model over that of what lands (heavier()): the program gives added mass as a share of everything, the floor too."""
    whole_ = 100 * ((out['kinetic'] + out['strain'] + out['contact'])[1:] / energy - 1)
    push = np.abs(out['push'][:, 2])
    half = (push[1:] + push[:-1]) / 2      # the impulse of the forces is half a step ahead of the speeds
    given = np.asarray(momentum, float)
    off = np.abs(np.abs(out['momentum'][1:, 2] - given[2]) - half)
    aside = np.abs(out['momentum'][1:, :2] - given[:2]).max(1)      # the floor has no friction: nothing pushes sideways
    size = float(np.linalg.norm(given))
    return {'lost': max(0.0, float(-whole_.min())), 'gained': max(0.0, float(whole_.max())), 'momentum': 100 * float(off.max()) / size, 'aside': 100 * float(aside.max()) / size,
            'added': share * float(out['added'].max()), 'hourglass': 100 * float(np.abs(out['hourglass']).max()) / energy}


def failed(checks: dict, held: bool = False) -> list:
    """What of balance() is outside its limit, in words. held: a body is held by something else than the contact, so its momentum is not the contact's alone."""
    rows_ = [('energy lost', checks['lost'], ENERGY), ('energy gained', checks['gained'], ENERGY), ('added mass', checks['added'], ADDED), ('hourglass energy', checks['hourglass'], HOURGLASS)]
    if not held:
        rows_ += [('momentum off', checks['momentum'], MOMENTUM), ('momentum sideways', checks['aside'], MOMENTUM)]
    return [f'{name} {value:.2f} % (limit {limit:g} %)' for name, value, limit in rows_ if not value <= limit]


def force(out: dict, count: int = 1500):
    """(time, force of the contact N): the slope of the impulse, over even stretches of time no shorter than a step."""
    push, t = np.abs(out['push'][:, 2]), out['time']
    keep = np.unique(np.searchsorted(t, np.linspace(0, t[-1], min(count, len(t)))).clip(0, len(t) - 1))
    return (t[keep][1:] + t[keep][:-1]) / 2, np.diff(push[keep]) / np.diff(t[keep])


def pressed(t, f, share: float = 1e-3) -> tuple:
    """(start, end) of the first time the two press."""
    on = f > share * f.max()
    first = int(np.argmax(on))
    later = np.nonzero(~on[first:])[0]
    last = first + int(later[0]) if len(later) else len(f) - 1
    return float(t[max(first - 1, 0)]), float(t[last])


def start_of(nodes, solids: list) -> tuple:
    """(kinetic energy mJ, momentum N s, mass t) of the solids with a speed, as given."""
    energy, momentum, mass = 0.0, np.zeros(3), 0.0
    for part in solids:
        if part.get('speed') is None:
            continue
        w = part['density'] * _weights(nodes, part['tets'])
        speed = np.broadcast_to(np.asarray(part['speed'], float), (*w.shape, 3))
        if part.get('spin') is not None:
            speed = speed + np.cross(part['spin'][0], nodes[part['tets']] - part['spin'][1])
        energy += 0.5 * float((w * (speed ** 2).sum(2)).sum())
        momentum += (w[..., None] * speed).sum((0, 1))
        mass += float(w.sum())
    return energy, momentum, mass


def heavier(nodes, solids: list) -> float:
    """The mass of all solids over the mass of those with a speed."""
    return sum(float(part['density'] * _weights(nodes, part['tets']).sum()) for part in solids) / start_of(nodes, solids)[2]


def tried(make, share: float) -> Run:
    """The run make() gives, at a step that adds no more than LIGHT % to what lands. The program's own table counts the floor in, so three steps are tried first and the step made shorter where needed."""
    run = make()
    step = run.step
    for _ in range(4):
        if not step:
            return run
        run.step = step
        added = share * float(run.go(4 * max(step, run.natural))['added'].max())      # it takes its own step where that is longer
        run = make()
        run.step = step
        if added <= LIGHT:
            break
        step *= 0.9 * math.sqrt(LIGHT / added)
        run.step = step
    return run


def faces_six(tets) -> np.ndarray:
    """The outside faces of these elements as (n, 6) nodes: three corners and the three middles."""
    every = np.concatenate([tets[:, list(face)] for face in FACES])
    _, first, count = np.unique(np.sort(every[:, :3], 1), axis=0, return_index=True, return_counts=True)
    return every[first[count == 1]]


# ---- a part or a glued group that lands on a rigid floor ----------------------------------------------------------------
PASSES = 4.0            # one stretch of the calculation: a sound wave goes along the part this many times
MOST_STRETCHES = 12     # then it stops, landed or not
PICTURES = 40           # in one stretch
AFTER = 2.0             # passes without contact before the landing is over
NEAR = 2.0              # times the element size at the contact: within this of a place that touched, the peak is not relied on
A, B = 0.5854101966249685, 0.1381966011250105


def slopes(nodes, tets) -> np.ndarray:
    """(m, 4, 10, 3): the slope of each shape function at the four points of each element, in the shape as meshed."""
    out = np.zeros((len(tets), 4, 10, 3))
    corner = np.array([[-1.0, -1, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
    x = nodes[tets]
    for p in range(4):
        at = np.full(4, B)
        at[p] = A
        local = np.zeros((10, 3))
        for k in range(4):
            local[k] = (4 * at[k] - 1) * corner[k]
        for one, two, mid in EDGES:
            local[mid] = 4 * (at[one] * corner[two] + at[two] * corner[one])
        out[:, p] = np.einsum('ka,mba->mkb', local, np.linalg.inv(np.einsum('ka,mkb->mba', local, x)).transpose(0, 2, 1))
    return out


def stresses(slope, moved, tets, young, nu) -> np.ndarray:
    """(m, 4, 6) MPa: xx yy zz xy yz zx at the four points, from the movement of the nodes. The strain is Green's, so turning as a rigid body gives none. young and nu: one for each element."""
    grow = np.einsum('mpkb,mka->mpab', slope, moved[tets])
    strain = (grow + grow.swapaxes(2, 3) + np.einsum('mpca,mpcb->mpab', grow, grow)) / 2
    shear = (young / (1 + nu))[:, None]
    lam = (young * nu / ((1 + nu) * (1 - 2 * nu)))[:, None] * np.trace(strain, axis1=2, axis2=3)
    return np.stack([*(shear * strain[..., a, a] + lam for a in range(3)), shear * strain[..., 0, 1], shear * strain[..., 1, 2], shear * strain[..., 0, 2]], 2)


def floor_under(x, thick: float):
    """A block of six elements under the points, its top at z = 0: (nodes, tets)."""
    low, high = x[:, :2].min(0), x[:, :2].max(0)
    middle, half = (low + high) / 2, 0.75 * max((high - low).max(), thick)
    corner = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)], float)
    nodes = np.column_stack([middle + (2 * corner[:, :2] - 1) * half, (corner[:, 2] - 1) * thick])
    tets = np.array([[0, 4, 6, 7], [0, 6, 2, 7], [0, 2, 3, 7], [0, 3, 1, 7], [0, 1, 5, 7], [0, 5, 4, 7]])
    y = nodes[tets]
    wrong = np.einsum('nd,nd->n', np.cross(y[:, 1] - y[:, 0], y[:, 2] - y[:, 0]), y[:, 3] - y[:, 0]) < 0
    tets[wrong] = tets[wrong][:, [0, 2, 1, 3]]
    pairs = np.concatenate([np.sort(tets[:, [a, b]], 1) for a, b, _ in EDGES])
    one, back = np.unique(pairs, axis=0, return_inverse=True)
    return np.concatenate([nodes, nodes[one].mean(1)]), np.concatenate([tets, back.reshape(6, -1).T + 8], 1)


@dataclass
class Landing:
    """The model of one landing: what is written, and what the answer is read with."""
    mesh: object                # fitted_fea.Mesh, mm, as drawn
    materials: list             # one for each solid of the mesh
    rotation: np.ndarray
    nodes: np.ndarray           # of the part, turned as it lands, its lowest point one gap above z = 0; then of the floor
    solids: list
    gap: float
    size: float                 # of the elements at the contact, mm
    wave: float                 # s: a sound wave goes along the part once

    @property
    def count(self) -> int:
        return len(self.mesh.nodes)


def prepare(mesh, materials: list, rotation, speed, spin=(0, 0, 0), centre=None) -> Landing:
    """materials: SolidMaterial of each solid, its density as weighed in the drop. speed mm/s and spin rad/s in the room; centre: mm, the point the speed is of, as drawn."""
    rotation = np.asarray(rotation, float)
    x = mesh.nodes @ rotation.T
    low = float(x[:, 2].min())
    outside = np.unique(mesh.faces[:, :3])
    lowest = outside[x[outside, 2] <= low + 0.02 * np.ptp(x[:, 2])]
    faces = mesh.faces[np.isin(mesh.faces[:, :3], lowest).any(1)][:, :3]
    size = float(np.linalg.norm(x[faces] - x[np.roll(faces, 1, axis=1)], axis=2).max(1).min())
    start = gap(size, float(np.ptp(mesh.nodes, axis=0).min()))
    x = x - [0, 0, low - start]
    about = np.zeros(3) if centre is None else rotation @ np.asarray(centre, float) - [0, 0, low - start]
    turning = float(np.linalg.norm(spin)) > 1e-6
    solids = []
    for number, material in enumerate(materials):
        solids.append({'tets': mesh.tets[mesh.solid == number], 'density': material.density * 1e-12, 'young': material.youngs / 1e6, 'nu': material.poisson, 'speed': np.asarray(speed, float),
                       'spin': (np.asarray(spin, float), about) if turning else None})
    slowest = min(math.sqrt(part['young'] / part['density']) for part in solids)
    block, cells = floor_under(x, max(5.0, 0.1 * float(np.ptp(x, axis=0).max())))
    solids.append({'tets': cells + len(x), 'density': 7.85e-9, 'young': 210000.0, 'nu': 0.3})
    return Landing(mesh, materials, rotation, np.concatenate([x, block]), solids, start, size, float(np.linalg.norm(np.ptp(mesh.nodes, axis=0))) / slowest)


def begin(folder: Path, landing: Landing, limit: float, stop=None, tell=None) -> Run:
    """Write the model and let the program read it."""
    count = landing.count
    top = faces_six(landing.solids[-1]['tets'])
    top = top[(np.abs(landing.nodes[top[:, :3], 2]) < 1e-9).all(1)]
    write(folder, landing.nodes, landing.solids, {n: (0, 1, 2) for n in range(count, len(landing.nodes))}, np.unique(landing.mesh.faces).tolist(), top, landing.gap)
    return tried(lambda: Run(folder, threads(len(landing.mesh.tets)), limit, stop, tell), heavier(landing.nodes, landing.solids))


def natural_step(folder: Path) -> float:
    """The step the program takes with no mass added, s: COURANT of the shortest in its list."""
    found = re.search(r'NODAL TIME STEP \(estimation\)\s+-+\s+TIME STEP\s+NODE NUMBER\s+([\d.E+-]+)', (folder / 'job_0000.out').read_text(errors='replace'))
    return COURANT * float(found.group(1)) if found else 0.0


def held_step(folder: Path) -> float | None:
    """The step to hold to, s, from the program's own table of the mass that takes: HELD of the step that would add 1 % (of everything, the floor too: tried() mends that). A few tiny elements then get a little mass and do not hold up the rest."""
    text = (folder / 'job_0000.out').read_text(errors='replace')
    row = re.search(r'^\s*1\.000E-02\s*\|\s*([\d.E+-]+)\s*\|\s*([\d.E+-]+)', text, re.M)
    return HELD * float(row.group(2)) if row else None


def minutes(elements: int, step: float | None, lasts: float) -> float:
    """About how long a calculation takes on this computer: measured 0.5 us for each element and step on 4 threads, 0.3 on 8 with a large mesh."""
    return elements * lasts / max(step or 1e-8, 1e-12) * (0.5e-6 if elements <= 20000 else 0.3e-6) / 60


def land(run: Run, landing: Landing) -> dict:
    """Solve until the part has left the floor (or MOST_STRETCHES): the numbers over time, the checks, and the most stress each node of each solid reached."""
    from mtstudio.physics.fitted_fea import _stress_by_part
    from mtstudio.physics.solid_fea import _von_mises
    mesh, count = landing.mesh, landing.count
    stretch, parts, over = PASSES * landing.wave, [], False
    young, nu = (np.array([getattr(m, key) for m in landing.materials])[mesh.solid] for key in ('youngs', 'poisson'))
    slope, solid = slopes(landing.nodes, mesh.tets), np.arange(len(landing.materials))
    energy, momentum, mass = start_of(landing.nodes, landing.solids)
    share = heavier(landing.nodes, landing.solids)
    top = when = None
    times, moves, seen, touched = [], [], [], np.zeros(count, dtype=bool)
    outside = np.unique(mesh.faces[:, :3])
    for number in range(1, MOST_STRETCHES + 1):
        parts.append(run.go(number * stretch, stretch / PICTURES))
        for path in sorted(run.folder.glob('jobA[0-9]*')):
            moment, moved = picture(path, landing.nodes)
            path.unlink()
            if times and moment <= times[-1] + 1e-12:
                continue
            nodes, part, mean = _stress_by_part(mesh, stresses(slope, moved, mesh.tets, young / 1e6, nu), solid)
            value = _von_mises(mean)
            if top is None:
                top, when = np.zeros(len(value)), np.zeros(len(value))
            higher = value > top
            top[higher], when[higher] = value[higher], moment
            touched[outside] |= landing.nodes[outside, 2] + moved[outside, 2] < landing.gap * 0.999
            shown = np.zeros(count)
            np.maximum.at(shown, nodes, value)
            times.append(moment)
            moves.append(moved[:count].astype(np.float32))
            seen.append(shown.astype(np.float32))
        out = joined(parts)
        checks = balance(out, energy, momentum, share)
        wrong = failed(checks)
        if wrong:
            raise Unreliable(wrong)
        t, f = force(out, 400 * number)
        on = np.nonzero(f > 1e-3 * f.max())[0] if f.max() > 0 else []
        if len(on) and t[-1] - t[on[-1]] > AFTER * landing.wave:
            over = True
            break
    if top is None or not len(on):
        raise ValueError('The part did not reach the floor in this calculation.')
    began, ended = float(t[max(on[0] - 1, 0)]), float(t[min(on[-1] + 1, len(t) - 1)])
    return {'nodes': nodes, 'solid': part, 'top': top, 'when': when, 'touched': touched, 'time': t, 'force': f, 'contact': (began, ended), 'over': over, 'checks': checks, 'mass': mass, 'energy': energy,
            'momentum': momentum, 'times': times, 'moves': moves, 'seen': seen, 'cycles': run.cycles, 'lasts': float(out['time'][-1])}


class Unreliable(ValueError):
    def __init__(self, wrong):
        super().__init__(f'This run did not pass its own checks: {"; ".join(wrong)}. No result is shown. A smaller element size may help.')
        self.wrong = wrong


def deformed(landing: Landing, moved) -> np.ndarray:
    """What is left of a movement of the nodes without the best-fitting rigid one, mm, in the room."""
    x = landing.nodes[:landing.count]
    y = x + moved
    a, b = x - x.mean(0), y - y.mean(0)
    u, _, v = np.linalg.svd(a.T @ b)
    turn = (u @ np.diag([1, 1, np.sign(np.linalg.det(u @ v))]) @ v)
    return b @ turn.T - a
