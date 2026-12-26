"""A first fatigue check from a static stress (audit SIM-044): stress-life (S-N) with the Goodman line for mean stress.

The load of the case is taken to repeat: 'pulsating' goes from nothing to the load and back (stress ratio R = 0), 'reversed' from the load
to the same load the other way (R = -1). The largest von Mises stress of the static run is the peak; for 'pulsating' the amplitude and the
mean are each half of it, for 'reversed' the amplitude is all of it and the mean is zero.

The endurance limit is estimated from the ultimate strength, as textbooks do when there is no test data (Shigley, Mechanical Engineering
Design, ch. 6): steel and iron 0.5 Su (at most 700 MPa) at a million cycles; aluminium, copper and other metals with no true endurance
limit 0.4 Su (at most 130 MPa) at 5e8 cycles; plastics and composites are not rated. It is then lowered for the surface (Marin ka = a Su^b)
and for size (kb 0.85). The S-N line runs straight on log-log axes from 0.9 Su at 1000 cycles to the endurance limit.

What this is not: no stress concentration factor for notches beyond what the mesh shows, no welds (welded joints have their own, much lower
curves: use a weld standard), no variable amplitude (Miner's rule), no temperature or corrosion. It is a first look, and says so.
"""
from __future__ import annotations

import math

SURFACE = {'ground': (1.58, -0.085), 'machined': (4.51, -0.265), 'hot-rolled': (57.7, -0.718), 'as-forged': (272.0, -0.995)}   # ka = a Su^b, Su in MPa
LOADING = ('pulsating', 'reversed')
SIZE_FACTOR = 0.85


def endurance(ultimate_mpa: float, category: str, name: str = '', surface: str = 'machined') -> tuple[float, float, str]:
    """(endurance limit MPa after the surface and size factors, the cycles it holds at, how it was found)."""
    word = f'{category} {name}'.lower()
    if any(key in word for key in ('steel', 'iron')):
        base, cycles, how = min(0.5 * ultimate_mpa, 700.0), 1e6, '0.5 Su (at most 700 MPa) at 1e6 cycles'
    elif category == 'metal':
        base, cycles, how = min(0.4 * ultimate_mpa, 130.0), 5e8, '0.4 Su (at most 130 MPa) at 5e8 cycles, a metal with no true endurance limit'
    else:
        raise ValueError(f'{name or category} has no fatigue rule here: only metals are rated.')
    a, b = SURFACE[surface]
    ka = min(a * ultimate_mpa ** b, 1.0)
    return base * ka * SIZE_FACTOR, cycles, f'{how}, times surface ({surface}) {ka:.2f} and size {SIZE_FACTOR}'


def check(peak_mpa: float, ultimate_mpa: float, category: str, name: str = '', loading: str = 'pulsating', cycles: float = 1e6,
          surface: str = 'machined') -> dict:
    """The fatigue factor (how many times the repeated stress may grow before the part fails at `cycles`) and the life at this stress."""
    if loading not in LOADING:
        raise ValueError(f'loading is {" or ".join(LOADING)}.')
    if surface not in SURFACE:
        raise ValueError(f'surface is one of {", ".join(SURFACE)}.')
    if not 1e3 <= cycles <= 1e10:
        raise ValueError('cycles is a number from 1000 to 1e10.')
    if not ultimate_mpa or ultimate_mpa <= 0:
        raise ValueError(f'{name or "The material"} has no ultimate strength in the material library: add ultimate_mpa.')
    se, se_cycles, how = endurance(ultimate_mpa, category, name, surface)
    amplitude, mean = (peak_mpa / 2, peak_mpa / 2) if loading == 'pulsating' else (peak_mpa, 0.0)
    high = 0.9 * ultimate_mpa
    slope = math.log10(high / se) / math.log10(se_cycles / 1e3)            # S = high * (N / 1e3) ** -slope
    limited = any(key in f'{category} {name}'.lower() for key in ('steel', 'iron'))   # steel and iron stop falling at the endurance limit
    strength = se if limited and cycles >= se_cycles else min(high * (cycles / 1e3) ** -slope, high)
    # Goodman: amplitude / S + mean / Su = 1 / n
    use = amplitude / strength + mean / ultimate_mpa
    factor = math.inf if use <= 0 else 1 / use
    reversed_equivalent = amplitude / max(1 - mean / ultimate_mpa, 1e-9)    # the fully reversed amplitude that does the same harm
    if reversed_equivalent >= high:
        life = 1e3
    elif reversed_equivalent <= se and limited:
        life = math.inf
    else:
        life = 1e3 * (high / reversed_equivalent) ** (1 / slope)
    return {'loading': loading, 'cycles': float(cycles), 'surface': surface, 'peak_mpa': peak_mpa, 'amplitude_mpa': amplitude, 'mean_mpa': mean,
            'endurance_mpa': se, 'strength_at_cycles_mpa': strength, 'factor': factor, 'life_cycles': life, 'endurance_from': how}
