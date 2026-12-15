"""Hand calculations of strength: welds, bolts, rivets, glued and clinched joints, rungs, treads and guard rails.

Every function gives rows, one per formula. A row says the formula, what was taken for granted, the load, the stress or force it makes, the limit, how much of
the limit is used, and where the formula or the limit comes from. Nothing is guessed: a strength nobody gave makes a row with status 'ask' that names it.

Units here: N, mm and MPa (N/mm2). The kernel turns its metres into mm before it calls these.

Where the formulas were read (2026-12-14). EN 1993-1-8 itself is not free to read, so each was checked against public pages that print it:
  fillet weld, simplified method (4.5.3.3): fu / (sqrt(3) x beta_w x gamma_M2)   dlubal.com formula 001967; ct.upt.ro, Application6
  beta_w 0.8 S235, 0.85 S275, 0.9 S355, 1.0 S460                                 dlubal.com article 001469; orangebook.arcelormittal.com (Bolts & welds)
  bolt shear alpha_v 0.6 or 0.5, tension 0.9, bearing, shear with tension        eurocodeapplied.com (bolt design properties); ideastatica.com (check of bolts)
  bearing k1 and alpha_b with e1, e2 and p1, of the 2005 edition                 ideastatica.com (check of bolts). The 2024 edition has another formula.
Not confirmed on a public page: the solid rivet rows of Table 3.4 (0.6 x strength x hole area, in shear and in tension). They are from memory and say so.
The loads on ladders, stairs and rails, each with its source, are in Specs/hand_check_loads.json.
"""
from __future__ import annotations

import math

NOTE = 'Hand calculation. It does not replace a design check by a responsible engineer.'
EC3 = 'EN 1993-1-8:2005'
EVEN = 'the load is shared evenly and goes through the middle of the group'
UNCONFIRMED = 'Not confirmed: from memory of '


def _amount(value, unit):
    return kn(value) if unit == 'N' and value >= 10000 else f'{value:.0f} {unit}' if value >= 10000 else f'{value:.4g} {unit}'


def row(check, formula, assumption, load, stress, limit, unit, source, *, used=None):
    """One result. stress and limit are in `unit`; used overrides their ratio (two loads together)."""
    share = stress / limit if used is None else used
    return {'check': check, 'formula': formula, 'assumption': assumption, 'load': load, 'stress': _amount(stress, unit), 'limit': _amount(limit, unit), 'utilisation': share,
            'status': 'ok' if share <= 1 + 1e-9 else 'fail', 'source': source, 'note': NOTE}


def ask(check, what):
    """A check that could not be made: what the user has to give."""
    return {'check': check, 'formula': '', 'assumption': '', 'load': '', 'stress': '', 'limit': '', 'utilisation': None, 'status': 'ask', 'source': '', 'note': f'Not checked: {what}'}


def together(check, parts, assumption, load, source, formula):
    """Two loads at once: the sum of the shares (share, weight) may reach 1."""
    used = sum(share * weight for share, weight in parts)
    return row(check, formula, assumption, load, used, 1.0, 'of 1', source, used=used)


def kn(newton):
    return f'{newton / 1000:.4g} kN'


def loads(shear, tension, shared=''):
    parts = [f'{kn(force)} {name}' for force, name in ((shear, 'shear'), (tension, 'tension')) if force]
    return ' and '.join(parts) + (f' {shared}' if shared else '')


# ---------------------------------------------------------------- joints
def fillet_weld(shear, tension, beads, strength, correlation=1.0, factor=1.25):
    """beads: (leg, length) of each fillet weld that shares the load."""
    check, load = 'Fillet weld, throat stress', loads(shear, tension)
    if not load:
        return [ask(check, 'give the load, shear or tension in kN')]
    if not strength:
        return [ask(check, 'give the ultimate strength of the weaker part joined, in MPa')]
    area = sum(leg / math.sqrt(2) * length for leg, length in beads)
    if area <= 0:
        return [ask(check, 'give the leg and the length of the weld')]
    limit = strength / (math.sqrt(3) * correlation * factor)
    return [row(check, 'load / (throat x length), against fu / (1.732 x correlation x partial factor)', f'a right-angled weld with equal legs, throat 0.707 x leg, full size over its whole length; whichever way the load points; {EVEN}',
                load, math.hypot(shear, tension) / area, limit, 'MPa', f'{EC3} 4.5.3.3, simplified method')]


def class_strength(grade):
    """(ultimate strength, shear factor in the thread, its source) of a bolt class such as 8.8 or A4-70, or None."""
    text = str(grade or '').strip()
    if text.startswith('A') and '-' in text:
        return 10 * float(text.split('-')[1]), 0.5, 'stainless steel: the lower shear factor 0.5 is taken'
    try:
        ultimate = 100 * float(text.split('.')[0]) if '.' in text else 0.0
    except ValueError:
        return None
    if not ultimate:
        return None
    if text in ('4.6', '5.6', '8.8'):
        return ultimate, 0.6, ''
    return ultimate, 0.5, 'a class the Eurocode table does not list: the lower shear factor 0.5 is taken' if ultimate > 1000 else ''


def bearing(what, force, diameter, hole, fastener_strength, plate, plate_strength, end, side, pitch, factor, load):
    """Bearing on the hole wall, and the strip torn out to the edge. force: N on one plate from one fastener."""
    names = f'{what}, bearing on the plate', f'{what}, tear-out at the edge'
    missing = [word for value, word in ((plate, 'the thickness of the plate'), (plate_strength, 'the ultimate strength of the plate in MPa'), (end, 'the distance from the hole to the edge the load points at')) if not value]
    if missing:
        return [ask(name, 'give ' + ' and '.join(missing)) for name in names]
    side_ = side or end
    k1 = min(2.8 * side_ / hole - 1.7, 2.5)
    alpha = min(end / (3 * hole), fastener_strength / plate_strength, 1.0, *([pitch / (3 * hole) - 0.25] if pitch else []))
    if k1 <= 0 or alpha <= 0 or end <= hole / 2:
        return [{**ask(names[0], ''), 'status': 'fail', 'note': 'The hole is too near the edge or the next hole: the formula leaves no strength. Move it in. ' + NOTE}]
    guess = ('' if side else '; the side edge is as far as the end edge') + ('' if pitch else '; the next hole is at least 3.75 holes away')
    return [row(names[0], 'k1 x alpha_b x fu x d x t / partial factor', f'round holes of normal size, {end:.4g} mm from the middle of the hole to the edge{guess}; {EVEN}',
                load, force, k1 * alpha * plate_strength * diameter * plate / factor, 'N', f'{EC3} Table 3.4'),
            row(names[1], '2 x (edge distance - hole / 2) x t x fu / 1.732 / partial factor', f'two strips shear off between the hole and the edge; {EVEN}',
                load, force, 2 * (end - hole / 2) * plate * plate_strength / math.sqrt(3) / factor, 'N', 'plain mechanics, not a rule of the Eurocode')]


def bolts(shear, tension, count, grade, diameter, stress_area, *, hole=0.0, planes=1, threads=True, plate=0.0, plate_strength=0.0, end=0.0, side=0.0, pitch=0.0, factor=1.25):
    """count bolts share shear and tension (N, on the whole joint)."""
    if not shear and not tension:
        return [ask('Bolts', 'give the load, shear or tension in kN')]
    known = class_strength(grade)
    if known is None:
        return [ask('Bolts', 'give the strength class of the bolts, such as 8.8')]
    if not diameter or not stress_area:
        return [ask('Bolts', 'give the size of the bolts, such as M12')]
    ultimate, alpha, word = known
    load, out = loads(shear, tension, f'on {count} bolt{"s" * (count != 1)}'), []
    one_shear, one_tension = shear / count, tension / count
    most_shear = (alpha * ultimate * stress_area if threads else 0.6 * ultimate * math.pi / 4 * diameter ** 2) * planes / factor
    most_tension = 0.9 * ultimate * stress_area / factor
    extra = f'; {word}' if word and threads else ''
    where = 'the thread is in the shear plane' if threads else 'the plain shank is in the shear plane'
    if shear:
        out.append(row('Bolt in shear', 'shear factor x fub x area x planes / partial factor', f'{planes} shear plane{"s" * (planes != 1)}, {where}{extra}; {EVEN}', load, one_shear, most_shear, 'N', f'{EC3} Table 3.4'))
    if tension:
        out.append(row('Bolt in tension', '0.9 x fub x stress area / partial factor', f'no prying of the plate, and the head does not pull through it; {EVEN}', load, one_tension, most_tension, 'N', f'{EC3} Table 3.4'))
    if shear and tension:
        out.append(together('Bolt, shear and tension together', [(one_shear / most_shear, 1.0), (one_tension / most_tension, 1 / 1.4)], EVEN, load, f'{EC3} Table 3.4', 'shear share + tension share / 1.4'))
    if shear:
        out += bearing('Bolt', one_shear, diameter, hole or diameter, ultimate, plate, plate_strength, end, side, pitch, factor, load)
    return out


def rivets(shear, tension, count, kind, diameter, strength, *, shear_each=0.0, tension_each=0.0, hole=0.0, planes=1, plate=0.0, plate_strength=0.0, end=0.0, side=0.0, pitch=0.0, factor=1.25):
    """Solid rivets by the area of the filled hole; blind ones are hollow, so the force one carries must come from its maker."""
    if not shear and not tension:
        return [ask('Rivets', 'give the load, shear or tension in kN')]
    if not diameter:
        return [ask('Rivets', 'give the diameter of the rivets')]
    load, out, shares = loads(shear, tension, f'on {count} rivet{"s" * (count != 1)}'), [], []
    memory = f'{UNCONFIRMED}{EC3} Table 3.4'
    for force, word, given, areas in ((shear, 'shear', shear_each, planes), (tension, 'tension', tension_each, 1)):
        if not force:
            continue
        check, one = f'{"Blind" if kind == "blind" else "Solid"} rivet in {word}', force / count
        if given:
            made = row(check, f'tested force of one rivet{" x planes" * (word == "shear")} / partial factor', f'the force its maker or a test gives for these sheets; {EVEN}', load, one, given * areas / factor, 'N', 'the value you gave')
        elif kind == 'blind':
            out.append(ask(check, f'give the {word} force one rivet carries, from its maker. A blind rivet is hollow, so it has no simple formula'))
            continue
        elif not strength:
            out.append(ask(check, 'give the ultimate strength of the rivet in MPa'))
            continue
        else:
            made = row(check, f'0.6 x strength x area{" x planes" * (word == "shear")} / partial factor', f'the rivet fills its hole; {EVEN}', load, one, 0.6 * strength * math.pi / 4 * (hole or diameter) ** 2 * areas / factor, 'N', memory)
        out.append(made)
        shares.append(made['utilisation'])
    if len(shares) == 2:
        out.append(together('Rivet, shear and tension together', [(shares[0], 1.0), (shares[1], 1 / 1.4)], EVEN, load, memory, 'shear share + tension share / 1.4'))
    if shear:
        if not strength:
            out += [ask('Rivet, bearing on the plate', 'give the ultimate strength of the rivet in MPa')]
        else:
            out += bearing('Rivet', shear / count, diameter, hole or diameter, strength, plate, plate_strength, end, side, pitch, factor, load)
    return out


def bond(shear, tension, area, shear_strength, tension_strength, factor, name='Glued joint'):
    """A glued, soldered or brazed face: the mean stress on its area."""
    return _given(name, 'bond', shear, tension, area, 'the area of the bond', shear_strength, tension_strength, factor, 'load / area', 'MPa', 'strength',
                  f'the mean stress over the whole area; the real stress at the ends of the lap is higher, and peeling is not checked; {EVEN}')


def points(shear, tension, count, shear_each, tension_each, factor, name='Clinched joint'):
    """Clinch points and spot welds: the force one point held in a test."""
    return _given(name, 'point', shear, tension, count, 'the number of points', shear_each, tension_each, factor, 'load / number of points', 'N', 'tested force of one point',
                  f'the tested force holds for these sheets and this tool; no formula gives the strength of a clinch point; {EVEN}')


def _given(name, what, shear, tension, amount, missing, shear_limit, tension_limit, factor, formula, unit, kind, assumption):
    if not shear and not tension:
        return [ask(name, 'give the load, shear or tension in kN')]
    if not amount:
        return [ask(name, f'give {missing}')]
    load, out = loads(shear, tension), []
    for force, word, limit in ((shear, 'shear', shear_limit), (tension, 'tension', tension_limit)):
        if not force:
            continue
        if not limit:
            out.append(ask(f'{name}, {word}', f'give the {word} {kind}' + (' in MPa, from the data sheet of the product' if unit == 'MPa' else ' in kN, from a test') + '. The app has no value for it'))
        else:
            out.append(row(f'{name}, {word}', f'{formula}, against {kind} / safety factor', assumption, load, force / amount, limit / factor, unit, 'the value you gave'))
    if len(out) == 2 and all(each['utilisation'] is not None for each in out):
        out.append(together(f'{name}, shear and tension together', [(each['utilisation'], 1.0) for each in out], assumption, load, 'the careful sum of the two', 'shear share + tension share'))
    return out


# ---------------------------------------------------------------- beams
def _strength(check, formula, assumption, load, stress, yields, factor, source):
    if not yields:
        return ask(check, 'the material has no yield strength in the app: give the yield strength in MPa')
    return row(check, formula, f'{assumption}; safety {factor:g} against yield', load, stress, yields / factor, 'MPa', source)


def _bend(check, formula, assumption, load, bend, limit, youngs, source):
    if not youngs:
        return ask(check, 'the material has no stiffness (Young\'s modulus) in the app: add it to the material')
    return row(check, formula, assumption, load, bend, limit, 'mm', source)


def two_points(force, distance, span, inertia, youngs):
    """(moment, bend in the middle) of a beam on two supports with `force` at `distance` from each end; a force P in the middle is P/2 at each half."""
    return force * distance, force * distance * (3 * span ** 2 - 4 * distance ** 2) / (24 * youngs * inertia) if youngs else 0.0


def beam_under_point(what, force, span, inertia, modulus, youngs, yields, factor, limit, source, *, spots=1, distance=None, more=''):
    """Bending and bend of a rung or tread on two supports. spots 2: one `force` at `distance` from each end, else one in the middle."""
    moment, bend = two_points(force if spots == 2 else force / 2, distance if spots == 2 else span / 2, span, inertia, youngs)
    load = f'{kn(force)} in the middle' if spots == 1 else f'two loads of {kn(force)}, each {distance:.4g} mm from an end'
    held = f'a beam on two simple supports {span:.4g} mm apart, the load taken as a point{more}'
    return [_strength(f'{what}, bending', 'load x length / 4 / section modulus' if spots == 1 else 'load x distance / section modulus', held, load, moment / modulus, yields, factor, source),
            _bend(f'{what}, how far it bends', 'load x length^3 / (48 x E x I)' if spots == 1 else 'load x a x (3 x length^2 - 4 x a^2) / (24 x E x I)', held, load, bend, limit, youngs, source)]


def beam_under_spread(what, per_mm, span, modulus, yields, factor, load, source, more=''):
    """Bending of a tread or stringer under a load spread along it, N per mm."""
    return _strength(f'{what}, bending', 'load per length x length^2 / 8 / section modulus', f'a beam on two simple supports {span:.4g} mm apart{more}', load, per_mm * span ** 2 / 8 / modulus, yields, factor, source)


def side_rail(force, area, inertia, free, youngs, yields, factor, source):
    """A side rail of a ladder under a load along it: plain stress, and buckling between two fixings `free` mm apart."""
    load = f'{kn(force)} along one side rail'
    rows = [_strength('Side rail, along it', 'load / area', 'the load acts in the middle of the section', load, force / area, yields, factor, source)]
    if not youngs:
        return [*rows, ask('Side rail, buckling', 'the material has no stiffness (Young\'s modulus) in the app: add it to the material')]
    return [*rows, row('Side rail, buckling', 'Euler: 9.87 x E x I / length^2', f'a straight strut, free to turn at two fixings {free:.4g} mm apart; safety {factor:g}', load, force, math.pi ** 2 * youngs * inertia / free ** 2 / factor, 'N', source)]


def guard_rail(per_metre, spacing, height, post, rail, youngs, yields, factor, most, source):
    """post, rail: (second moment, section modulus) in mm4, mm3. The load of one bay first stands on one post, then in the middle of the rail."""
    force = per_metre * spacing / 1000
    load = f'{force:.4g} N sideways at the top ({per_metre:g} N/m x {spacing:.4g} mm between posts)'
    post_held = f'the post is held fast at its foot and free at its top, {height:.4g} mm up; the floor and the fixing under it do not give'
    rail_held = f'the rail lies on two simple supports, the posts, {spacing:.4g} mm apart'
    post_bend = force * height ** 3 / (3 * youngs * post[0]) if youngs else 0.0
    rail_bend = force * spacing ** 3 / (48 * youngs * rail[0]) + post_bend / 2 if youngs else 0.0
    return [_strength('Guard rail post, bending', 'load x height / section modulus', post_held, load, force * height / post[1], yields, factor, source),
            _bend('Guard rail post, how far it bends', 'load x height^3 / (3 x E x I)', post_held, load, post_bend, most, youngs, source),
            _strength('Guard rail, bending between posts', 'load x length / 4 / section modulus', rail_held, load, force * spacing / 4 / rail[1], yields, factor, source),
            _bend('Guard rail, how far it bends between posts', 'load x length^3 / (48 x E x I) + half the bend of the posts', rail_held, load, rail_bend, most, youngs, source)]


# ---------------------------------------------------------------- what the rows say together
def highest(rows):
    """The largest share used, or None when nothing could be worked out."""
    return max((each['utilisation'] for each in rows if each['utilisation'] is not None), default=None)


def passes(rows):
    """True only when every check was made and holds: a strength that is missing is not a pass."""
    return bool(rows) and all(each['status'] == 'ok' for each in rows)


def said(rows):
    """What the model tells: each check that fails, and what is missing."""
    out = []
    for each in rows:
        if each['status'] == 'fail':
            doubt = f' {each["source"]}.' if UNCONFIRMED in each['source'] else ''
            out.append(f'{each["check"]}: {100 * each["utilisation"]:.0f} % of what is allowed ({each["stress"]} against {each["limit"]}) under {each["load"]}.{doubt} {NOTE}' if each['utilisation'] is not None
                       else f'{each["check"]}: {each["note"]}')
    out += list(dict.fromkeys(f'{each["check"]}. {each["note"]}' for each in rows if each['status'] == 'ask'))
    return out
