"""Gas path of the GasTurbine model: cycle, then a mean-line calculation of every blade row. Prints the table the model uses.

    python tools/models/gas_turbine_path.py            the tables as text
    python tools/models/gas_turbine_path.py --json     the same as JSON
    python tools/models/gas_turbine_path.py --mt       writes User Library/GasTurbine/Parts/Made/GasPath.mt, the table every part reads

Level: first-pass preliminary design (constant gas properties per component, repeating stages, 50 % reaction at mean radius in the
compressor). Good enough to size annuli, blade heights, angles and counts consistently. It is NOT an aerodynamic design: no losses per
row, no radial equilibrium, no off-design, no stress beyond the two quick checks printed at the end.
"""
import json
import math
import sys
from pathlib import Path

R = 287.0
# --- targets (class figures from public data, see Documents/Specification) and assumptions
POWER = 50.0e6       # W electrical
RPM = 6600.0
PR = 20.0
T1, P1 = 288.15, 101325.0
ETA_POLY_C = 0.905   # assumption
ETA_POLY_T = 0.876   # assumption, with cooling losses lumped in
ETA_MECH_GEN = 0.975 # assumption: bearings, gear, generator
CPC, GC = 1015.0, 1.394   # mean over compression
CPT, GT = 1185.0, 1.320   # mean over expansion
CPB = 1235.0               # mean over combustion, compressor exit to turbine inlet
CPE = 1105.0               # mean from ambient to exhaust temperature, for the overall heat balance
DP_COMB = 0.045      # assumption
P_IN_LOSS, P_EX = 0.0, 1.03   # diffuser exit total over ambient
LHV = 50.0e6
COOL = 0.14          # cooling and leakage air, fraction of inlet; returns through the turbine, half of it doing work (assumption)
W_IN = 122.0         # kg/s, so that exhaust flow comes near 124.7 with fuel
OMEGA = RPM * 2 * math.pi / 60

NC, NT = 14, 4
PRIMES = [n for n in range(7, 200) if all(n % k for k in range(2, int(n ** 0.5) + 1))]


def prime(n):
    return min(PRIMES, key=lambda p: abs(p - n))


def static(T0, p0, V, cp, g):
    T = T0 - V * V / 2 / cp
    p = p0 * (T / T0) ** (g / (g - 1))
    return T, p, p / R / T


def annulus(W, T0, p0, V, Vx, rm, cp, g):
    T, p, rho = static(T0, p0, V, cp, g)
    A = W / rho / Vx
    h = A / (2 * math.pi * rm)
    return rm - h / 2, rm + h / 2, A, T, p


def cycle():
    T2 = T1 * PR ** ((GC - 1) / GC / ETA_POLY_C)
    wc = CPC * (T2 - T1)
    p3 = P1 * PR * (1 - DP_COMB)
    work = POWER / ETA_MECH_GEN + W_IN * wc           # turbine shaft power needed
    lo, hi = 1300.0, 2000.0
    for _ in range(60):                               # turbine inlet temperature that gives the power
        T3 = (lo + hi) / 2
        wg = W_IN * (1 - COOL)
        fuel = wg * CPB * (T3 - T2) / (LHV * 0.995 - CPB * (T3 - T1))
        wt = wg + fuel + COOL * W_IN * 0.5            # half the cooling air does work
        T4 = T3 * (P1 * P_EX / p3) ** ((GT - 1) / GT * ETA_POLY_T)
        got = wt * CPT * (T3 - T4)
        lo, hi = (lo, T3) if got > work else (T3, hi)
    wout = W_IN + fuel
    wg0 = wg + fuel
    T4mix = T1 + (fuel * LHV * 0.995 - POWER / ETA_MECH_GEN) / (wout * CPE)      # exhaust from the overall heat balance
    return dict(T2=T2, wc=wc, p2=P1 * PR, p3=p3, T3=T3, fuel=fuel, T4=T4, T4mix=T4mix, w_turb_in=wg0, w_work=wt, w_out=wout,
                eff=POWER / (fuel * LHV), work=work)


def compressor(c):
    """Repeating stages; the tip falls and the hub rises. Row 0 is the inlet guide vane."""
    rows = []
    dT = (c['T2'] - T1) / NC
    # stage loading weighted: the first and last stages take a little less
    weight = [0.86 + 0.14 * math.sin(math.pi * min(1, (i + 0.5) / 4) / 2) if i < 4 else 1 - 0.10 * max(0, (i - 9)) / 5 for i in range(NC)]
    s = sum(weight)
    T0, p0 = T1, P1
    for i in range(NC):
        f = i / (NC - 1)
        Vx = 172 - 30 * f
        rm = 0.424 + 0.034 * f
        U = OMEGA * rm
        dt = dT * NC * weight[i] / s
        psi = CPC * dt / U ** 2
        phi = Vx / U
        dth = CPC * dt / U
        Vt1 = (U - dth) / 2 if i else max(0.0, (U - dth) / 2 - 25)     # 50 % reaction (stage 1 a little less preswirl)
        Vt2 = Vt1 + dth
        V1 = math.hypot(Vx, Vt1)
        hub, tip, A, T, p = annulus(W_IN, T0, p0, V1, Vx, rm, CPC, GC)
        b1 = math.degrees(math.atan((U - Vt1) / Vx)); b2 = math.degrees(math.atan((U - Vt2) / Vx))
        a1 = math.degrees(math.atan(Vt1 / Vx)); a2 = math.degrees(math.atan(Vt2 / Vx))
        h = tip - hub
        a = math.sqrt(GC * R * T)
        Mrel = math.hypot(Vx, OMEGA * tip - Vt1) / a
        W1 = Vx / math.cos(math.radians(b1)); W2 = Vx / math.cos(math.radians(b2))
        ar = 2.1 - 0.75 * f
        chord = max(0.034, h / ar)
        sol = 1.25 if i < 3 else 1.2
        zr = prime(2 * math.pi * rm * sol / chord)
        zs = prime(2 * math.pi * rm * sol * 1.08 / (chord * 0.92))
        zs = 4 * round(zs / 4)          # whole vanes in each casing half; the blade counts stay prime, so no common factor
        DF = 1 - W2 / W1 + abs(W1 * math.sin(math.radians(b1)) - W2 * math.sin(math.radians(b2))) / (2 * sol * W1)
        T0n = T0 + dt
        p0n = p0 * (T0n / T0) ** (GC / (GC - 1) * ETA_POLY_C)
        rows.append(dict(stage=i + 1, hub=hub, tip=tip, rm=rm, h=h, A=A, U=U, Utip=OMEGA * tip, Vx=Vx, phi=phi, psi=psi, T0=T0n, p0=p0n,
                         PR=p0n / p0, b1=b1, b2=b2, a1=a1, a2=a2, Mrel=Mrel, deHaller=W2 / W1, DF=DF, chord=chord, zr=zr, zs=zs,
                         svChord=chord * 0.92))
        T0, p0 = T0n, p0n
    # exit of the last stator
    V = 130.0
    hub, tip, A, T, p = annulus(W_IN, T0, p0, V, V, 0.458, CPC, GC)
    return rows, dict(hub=hub, tip=tip, Vx=V)


def turbine(c):
    rows = []
    dh = c['work'] / c['w_work']
    share = [0.275, 0.265, 0.245, 0.215]
    T0, p0 = c['T3'], c['p3']
    w = [c['w_turb_in'] + COOL * W_IN * x for x in (0.30, 0.65, 0.88, 1.0)]
    for i in range(NT):
        rm = [0.590, 0.602, 0.618, 0.640][i]
        U = OMEGA * rm
        psi = dh * share[i] / U ** 2
        phi = [0.42, 0.52, 0.65, 0.80][i]
        Vx = phi * U
        Re = [0.36, 0.40, 0.44, 0.48][i]
        # velocity triangles from loading, flow coefficient and reaction
        b3 = math.atan((psi / 2 + Re) / phi); b2 = math.atan((psi / 2 - Re) / phi)
        a3 = math.atan(math.tan(b3) - 1 / phi); a2 = math.atan(math.tan(b2) + 1 / phi)
        V2 = Vx / math.cos(a2)
        hub2, tip2, A2, T2s, p2s = annulus(w[i], T0, p0 * 0.985, V2, Vx, rm, CPT, GT)
        T0n = T0 - dh * share[i] / CPT
        p0n = p0 * (T0n / T0) ** (GT / (GT - 1) / ETA_POLY_T)
        V3 = Vx / math.cos(a3)
        hub3, tip3, A3, T3s, p3s = annulus(w[i], T0n, p0n, V3, Vx, rm, CPT, GT)
        h = tip3 - hub3
        cxr = h / [1.25, 1.9, 2.5, 3.0][i]
        cxv = cxr * [1.25, 1.2, 1.15, 1.1][i]
        zr = prime(2 * math.pi * rm * [1.25, 1.2, 1.15, 1.1][i] / (cxr * 1.15))
        zv = 2 * round(math.pi * rm / (cxv * 1.35) / 1)
        rows.append(dict(stage=i + 1, rm=rm, hub2=hub2, tip2=tip2, hub3=hub3, tip3=tip3, h2=tip2 - hub2, h3=h, A3=A3, U=U, Utip=OMEGA * tip3,
                         Vx=Vx, psi=psi, phi=phi, react=Re, a2=math.degrees(a2), b2=math.degrees(b2), b3=math.degrees(b3), a3=math.degrees(a3),
                         M2=V2 / math.sqrt(GT * R * T2s), M3=V3 / math.sqrt(GT * R * T3s), T0in=T0, T0=T0n, p0=p0n, PR=p0 / p0n,
                         cxr=cxr, cxv=cxv, zr=zr, zv=zv, AN2=A3 * RPM ** 2))
        T0, p0 = T0n, p0n
    return rows


def stations(cr, tr):
    """Axial place of every row, x = 0 at the front flange of the compressor casing, flow along +x. mm."""
    x = 0.100
    igv = dict(x=x, chord=0.110, z=24); x += 0.110 * 0.95 + 0.030
    for r in cr:
        st = (r['b1'] + r['b2']) / 2; sv = (r['a1'] + r['a2']) / 2
        r['axR'] = r['chord'] * math.cos(math.radians(st)); r['axS'] = r['svChord'] * math.cos(math.radians(sv))
        gap = max(0.009, 0.16 * r['axR'])
        r['xR'] = x + r['axR'] / 2; x += r['axR'] + gap
        r['xS'] = x + r['axS'] / 2; x += r['axS'] + gap
    comp_end = x
    x = comp_end + 1.050                                   # diffuser and combustor (assumption)
    t0 = x
    for r in tr:
        gap = [0.028, 0.030, 0.034, 0.040][r['stage'] - 1]
        r['xV'] = x + r['cxv'] / 2; x += r['cxv'] + gap
        r['xB'] = x + r['cxr'] / 2; x += r['cxr'] + gap
    return dict(igv=igv, compressorEnd=comp_end, turbineStart=t0, turbineEnd=x)


def lines(cr, cx, tr, st):
    """Hub and tip radius at the gaps between rows (metres): the annulus is straight from one gap to the next, so discs, casings and
    blades all share the same cones."""
    def at(points, x):
        if x <= points[0][0]: return points[0][1]
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            if x <= xb: return ya + (yb - ya) * (x - xa) / (xb - xa)
        return points[-1][1]
    front = [(r['xR'] - r['axR'] / 2, r['hub'], r['tip']) for r in cr] + [(st['compressorEnd'], cx['hub'], cx['tip'])]
    gaps = [cr[0]['xR'] - cr[0]['axR'] / 2 - 0.015]
    for i, r in enumerate(cr):
        gaps.append((r['xR'] + r['axR'] / 2 + r['xS'] - r['axS'] / 2) / 2)
        gaps.append((r['xS'] + r['axS'] / 2 + (cr[i + 1]['xR'] - cr[i + 1]['axR'] / 2)) / 2 if i + 1 < len(cr) else r['xS'] + r['axS'] / 2 + 0.006)
    comp = [(x, at([(a, h) for a, h, _ in front], x), at([(a, t) for a, _, t in front], x)) for x in gaps]
    pts = [(st['turbineStart'] - 0.01, tr[0]['hub2'], tr[0]['tip2'])]
    for i, r in enumerate(tr):
        if i == 0:                                         # later vane exits follow the straight line between blade rows: a smooth annulus
            pts.append((r['xV'] + r['cxv'] / 2, r['hub2'], r['tip2']))
        pts.append((r['xB'] + r['cxr'] / 2, r['hub3'], r['tip3']))
    gaps = [st['turbineStart'] - 0.01]
    for i, r in enumerate(tr):
        gaps.append((r['xV'] + r['cxv'] / 2 + r['xB'] - r['cxr'] / 2) / 2)
        gaps.append((r['xB'] + r['cxr'] / 2 + tr[i + 1]['xV'] - tr[i + 1]['cxv'] / 2) / 2 if i + 1 < len(tr) else r['xB'] + r['cxr'] / 2 + 0.012)
    turb = [(x, at([(a, h) for a, h, _ in pts], x), at([(a, t) for a, _, t in pts], x)) for x in gaps]
    return comp, turb


def write_mt(cr, cx, tr, st, path):
    comp, turb = lines(cr, cx, tr, st)
    tan = lambda d: math.tan(math.radians(d))
    L = lambda name, values, note: (name, 'Length', [f'{v * 1000:.2f} mm' for v in values], note)
    N = lambda name, values, note: (name, 'Real', [f'{v:.4f}' for v in values], note)
    I = lambda name, values, note: (name, 'Integer', [str(v) for v in values], note)
    nextin = [r['a1'] for r in cr[1:]] + [0.0]
    rows = [
        L('compressorGapX', [p[0] for p in comp], 'axial place of the gap before rotor 1, after rotor 1, after stator 1, after rotor 2 ...'),
        L('compressorHub', [p[1] for p in comp], 'hub radius of the annulus at those gaps'),
        L('compressorTip', [p[2] for p in comp], 'casing radius of the annulus at those gaps'),
        L('rotorX', [r['xR'] for r in cr], 'middle of each compressor rotor row'),
        L('rotorChord', [r['axR'] for r in cr], 'its axial chord'),
        I('rotorCount', [r['zr'] for r in cr], 'its number of blades'),
        L('statorX', [r['xS'] for r in cr], 'middle of each compressor stator row'),
        L('statorChord', [r['axS'] for r in cr], 'its axial chord'),
        I('statorCount', [r['zs'] for r in cr], 'its number of vanes'),
        L('compressorMean', [r['rm'] for r in cr], 'mean radius of each stage'),
        N('compressorSpeed', [r['U'] / r['Vx'] for r in cr], 'blade speed over axial velocity at the mean radius'),
        N('compressorSwirl1', [tan(r['a1']) for r in cr], 'swirl over axial velocity before each rotor'),
        N('compressorSwirl2', [tan(r['a2']) for r in cr], 'swirl after each rotor'),
        N('compressorSwirl3', [tan(a) for a in nextin], 'swirl after each stator (the last one straightens the flow)'),
        L('turbineGapX', [p[0] for p in turb], 'axial place of the gap before vane 1, after vane 1, after blade 1, after vane 2 ...'),
        L('turbineHub', [p[1] for p in turb], 'hub radius of the annulus at those gaps'),
        L('turbineTip', [p[2] for p in turb], 'casing radius of the annulus at those gaps'),
        L('vaneX', [r['xV'] for r in tr], 'middle of each turbine vane row'),
        L('vaneChord', [r['cxv'] for r in tr], 'its axial chord'),
        I('vaneCount', [r['zv'] for r in tr], 'its number of vanes'),
        L('bladeX', [r['xB'] for r in tr], 'middle of each turbine blade row'),
        L('bladeChord', [r['cxr'] for r in tr], 'its axial chord'),
        I('bladeCount', [r['zr'] for r in tr], 'its number of blades'),
        L('turbineMean', [r['rm'] for r in tr], 'mean radius of each stage'),
        N('turbineSpeed', [1 / r['phi'] for r in tr], 'blade speed over axial velocity at the mean radius'),
        N('turbineSwirl1', [0.0] + [-tan(r['a3']) for r in tr[:-1]], 'swirl before each vane row'),
        N('turbineSwirl2', [tan(r['a2']) for r in tr], 'swirl after each vane row'),
        N('turbineSwirl3', [-tan(r['a3']) for r in tr], 'swirl after each blade row'),
    ]
    out = ['MT GasPath {',
           '  // Written by tools/models/gas_turbine_path.py --mt from the cycle and mean-line calculation. Change the calculation, not this file.',
           '  descriptor { role Part; version "0.1"; usage Template; }', '',
           '  about { summary "The gas path of the GasTurbine: for every blade row its axial place, chord, count, annulus and velocity triangle at the mean radius. One table, read by the discs, blades, vanes and casings, so they always fit each other. Machine axis X, x = 0 at the front flange of the compressor casing, flow along +X."; useWhen "Use it in any part of the GasTurbine that follows the gas path."; }', '',
           '  outputs {']
    out += [f'    output List<{t}> {n} source steps.{n};' for n, t, _, _ in rows]
    out += ['  }', '', '  steps {']
    for n, t, v, note in rows:
        out += [f'    // {note}', f'    let List<{t}> {n} = [{", ".join(v)}];']
    out += ['  }', '}', '']
    path.write_text('\n'.join(out), encoding='utf-8', newline='\n')


def blade_root_stress(area, taper, rho):
    """Mean centrifugal stress at the hub section of a tapered blade: rho w^2 A/(4 pi) (1 + taper) x 2 /... first estimate."""
    return rho * OMEGA ** 2 * area / (2 * math.pi) * (1 + taper) / 2


def main():
    c = cycle(); cr, cx = compressor(c); tr = turbine(c); st = stations(cr, tr)
    if '--mt' in sys.argv:
        path = Path(__file__).resolve().parents[2] / 'model_library/User Library/GasTurbine/Parts/Made/GasPath.mt'
        write_mt(cr, cx, tr, st, path); print(path); return
    if '--json' in sys.argv:
        print(json.dumps(dict(cycle=c, compressor=cr, exit=cx, turbine=tr, stations=st), indent=1)); return
    print('CYCLE', {k: round(v, 4 if v < 10 else 1) for k, v in c.items()})
    for title, rows in (('COMPRESSOR', cr), ('TURBINE', tr)):
        keys = list(rows[0]); print(title); print(' '.join(f'{k:>8}' for k in keys))
        for r in rows:
            print(' '.join(f'{(f"{v:.4g}" if isinstance(v, float) else v):>8}' for v in r.values()))
    print('EXIT', cx, st)
    print('compressor blade 1 hub stress, steel/titanium', *(round(blade_root_stress(cr[0]['A'], 0.4, d) / 1e6) for d in (7800, 4430)), 'MPa')
    print('turbine blade 4 hub stress', round(blade_root_stress(tr[-1]['A3'], 0.4, 8200) / 1e6), 'MPa')


if __name__ == '__main__':
    main()
