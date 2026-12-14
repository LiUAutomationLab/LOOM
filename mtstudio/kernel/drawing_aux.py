"""Auxiliary views (MT_DRAWINGS.md section 6): a view looking square-on at something the principal views see at an angle,
so that its true size and shape can be read and dimensioned.

Two things need one: a hole whose axis is not along x, y or z (its circle is only round when seen along the axis) and a
planar face that is not parallel to a principal plane (it shows true size only when seen along its normal). The view
direction is the hole's axis or the face's outward normal; the view's horizontal runs along the fold line, the direction
common to the parent view's plane and the new view's plane, so the new view lines up with its parent (ISO 5456-2).
A view arrow with the view's letter on the parent shows where it is looked at from."""
import math

from mtstudio.kernel.drawing_features import DRAFT_LIMIT_DEG, axis_of, is_draft  # noqa: F401  (is_draft: a mould draft wants no view)

MAX_AUXILIARY = 3


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _same(a, b):
    return abs(_dot(_unit(a), _unit(b)) - 1) < 1e-6


def view_axes(normal, parent_normal, parent_x):
    """(normal, xdir) of an auxiliary view: x is the fold line, perpendicular to both the new and the parent normal."""
    n = _unit(normal)
    fold = _cross(parent_normal, n)
    x = _unit(fold) if math.sqrt(_dot(fold, fold)) > 1e-6 else _unit(parent_x)
    return n, x


PATTERN_DIRECTIONS = 4        # inclined faces square to one model axis that face this many ways or more at one step are copies turned about it
# (4, not 3: a groove's two walls and back are three ways 90 deg apart and are one cut, not a pattern; ribs face two ways each, so three ribs are six)


def patterned(normals):
    """The normals that belong to faces turned round a model axis by a circular pattern (ribs, spokes, a hex): each square to the
    axis (within the draft limit), facing PATTERN_DIRECTIONS ways or more at one equal step that goes into 360 deg. The pattern's
    note and the copy seen square-on in a principal view state them, so they want no auxiliary view each. A face off that step
    (an angled groove beside the ribs) keeps its view."""
    flat_within = math.sin(math.radians(DRAFT_LIMIT_DEG))
    near = lambda x, y: min(abs(x - y) % 360.0, 360.0 - abs(x - y) % 360.0) <= 1.0
    out = set()
    for k in range(3):
        square = [n for n in normals if abs(_unit(n)[k]) <= flat_within]
        angle = {n: math.degrees(math.atan2(*reversed([_unit(n)[i] for i in range(3) if i != k]))) % 360.0 for n in square}
        ways = []
        for n in square:
            if not any(near(angle[n], w) for w in ways):
                ways.append(angle[n])
        best = []
        for start in ways:
            for other in ways:
                step = (other - start) % 360.0
                if step < 5.0 or abs(360.0 / step - round(360.0 / step)) > 0.02:
                    continue
                members = [w for w in ways if near(((w - start) % 360.0) % step, 0.0) or near(((w - start) % 360.0) % step, step)]
                if len(members) > len(best):
                    best = members
        if len(best) >= PATTERN_DIRECTIONS:
            out.update(n for n in square if any(near(angle[n], w) for w in best))
    return out


def _rectangle(points):
    """(width, height) of a face whose outline is four points of a rectangle, else None."""
    points = list({tuple(round(c, 7) for c in p): tuple(p) for p in points}.values())      # a corner may be listed once per edge
    if len(points) != 4:
        return None
    d = sorted(math.dist(points[i], points[j]) for i in range(4) for j in range(i + 1, 4))
    ok = abs(d[0] - d[1]) < 1e-7 and abs(d[2] - d[3]) < 1e-7 and abs(d[4] - d[5]) < 1e-7 and abs(d[0] ** 2 + d[2] ** 2 - d[4] ** 2) < 1e-9
    return (round(d[0], 6), round(d[2], 6)) if ok else None


def needs_of(extraction):
    """The directions that want a view square-on: [{'normal', 'why'}], most asked for first, without repeats.
    The two walls of a groove face each other (normals n and -n) and are the same plain rectangle: one view along n shows the near wall
    square-on and, through the part, the far one the same size, so the pair asks for one view, not two (the far wall's size is read from the
    near one: Annotator.place_inclined notes it as the same shape as the face dimensioned in that view)."""
    found = []
    sizes = {}                  # normal -> sizes of the rectangular inclined faces facing that way
    for feature in extraction['features']:
        for face in feature.get('inclined', ()):
            sizes.setdefault(tuple(round(c, 6) for c in _unit(face['normal'])), []).append(_rectangle(face.get('points') or []))
    pair = lambda n: sizes.get(tuple(round(-c, 6) for c in _unit(n)))
    mirrored = lambda n: (lambda other: bool(other) and None not in other and None not in sizes[tuple(round(c, 6) for c in _unit(n))]
                          and sorted(other) == sorted(sizes[tuple(round(c, 6) for c in _unit(n))]))(pair(n))
    turned = patterned([tuple(face['normal']) for feature in extraction['features'] for face in feature.get('inclined', ())
                        if axis_of(face['normal']) is None and not is_draft(face['normal'])])

    def add(normal, why, flexible=False):
        """A view direction wanted. `flexible` ones (the axis of a boss, a cone, a ring) can be looked at from either end, so they
        share the view of a face or a hole looking the opposite way, and take its side."""
        if axis_of(normal) is not None or (why == 'an inclined face' and (is_draft(normal) or tuple(normal) in turned)):
            return
        for entry in found:
            if _same(entry['normal'], normal) or ((flexible or entry['flexible']) and _same(entry['normal'], tuple(-c for c in normal))):
                entry['count'] += 1
                if entry['flexible'] and not flexible:
                    entry['normal'], entry['flexible'] = _unit(normal), False
                return
        found.append({'normal': _unit(normal), 'why': why, 'count': 1, 'flexible': flexible})
    for feature in extraction['features']:
        if feature.get('needs_aux'):
            axis = feature['needs_aux']
            add(axis if feature.get('depth') is None and feature.get('through') else tuple(-c for c in axis), 'an inclined hole')
        for face in feature.get('inclined', ()):
            add(face['normal'], 'an inclined face', flexible=mirrored(face['normal']))
        for axis in feature.get('inclined_axes', ()):
            add(axis, 'an inclined cone, boss or ring', flexible=True)
    return sorted(found, key=lambda e: -e['count'])[:MAX_AUXILIARY]


MAX_MATE_VIEWS = 2


def mate_view_normal(axis, normals):
    """The direction of a view that has `axis` in its plane (a view whose normal is square to the axis), or None when one of `normals`
    already is: the axis lies along no principal view, so a mate offset along it would otherwise have no true length anywhere.
    The new normal is square to the axis and to the principal direction the axis is least along, which keeps it off the others."""
    axis = _unit(axis)
    if any(abs(_dot(axis, _unit(n))) < 1e-6 for n in normals):
        return None
    least = min(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), key=lambda e: abs(_dot(axis, e)))
    return _unit(_cross(axis, least))


def plan_auxiliary(extraction, hand, automatic, principal, used, mate_axes=()):
    """Views to draw: [{'letter', 'parent', 'normal'}], the ones written in the source first. `principal` is
    [(id, normal, xdir)] of the placed principal views; `used` the letters already taken; `mate_axes` the inclined axes of mate
    offsets to dimension (each gets a view with the axis in its plane when no view has one)."""
    plans = [dict(entry) for entry in hand]
    taken = set(used) | {entry['letter'] for entry in hand}
    if automatic:
        for need in needs_of(extraction):
            if any(_same(p['normal'], need['normal']) for p in plans):
                continue
            letter = next((chr(c) for c in range(65, 91) if chr(c) not in taken), None)
            if letter is None:
                break
            taken.add(letter)
            plans.append({'letter': letter, 'parent': None, 'normal': need['normal']})
        added = 0
        for axis in mate_axes:                       # a mate along an inclined axis: a view with the axis in its plane
            normal = mate_view_normal(axis, [*(p[1] for p in principal), *(plan['normal'] for plan in plans)])
            letter = next((chr(c) for c in range(65, 91) if chr(c) not in taken), None)
            if normal is None or letter is None or added >= MAX_MATE_VIEWS:
                continue
            taken.add(letter)
            added += 1
            plans.append({'letter': letter, 'parent': None, 'normal': normal})
    for plan in plans:                               # the parent: the principal view the new direction lies most within
        if plan.get('parent') in [p[0] for p in principal]:
            continue
        plan['parent'] = min(principal, key=lambda p: (abs(_dot(_unit(p[1]), _unit(plan['normal']))), p[0] != 'front'))[0] if principal else None
    return plans


def build_auxiliary(compound, plan, parent_axes, deflection):
    """The projected part for one plan: {'letter', 'plan', 'normal', 'xdir', 'visible', 'tangent', 'hidden', 'extent'} or None."""
    from mtstudio.kernel.drawing_sheet import _extent, project_view
    normal, xdir = view_axes(plan['normal'], parent_axes[0], parent_axes[1])
    lines = project_view(compound, (normal, xdir), deflection, hidden=False)
    if not lines['visible']:
        return None
    return {'letter': plan['letter'], 'plan': plan, 'normal': normal, 'xdir': xdir, 'aux': True, **lines, 'extent': _extent(lines)}


def draw_view_arrow(out, parent, normal, letter, narrow, wide, arrowhead):
    """The view arrow on the parent view: it points at the part from the side the new view looks from, with the letter."""
    dx, dy = _dot(normal, parent.x), _dot(normal, parent.y)
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return
    ux, uy = dx / length, dy / length
    x0, y0, x1, y1 = parent.rect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    reach = min(((x1 - cx) / abs(ux)) if abs(ux) > 1e-9 else math.inf, ((y1 - cy) / abs(uy)) if abs(uy) > 1e-9 else math.inf)
    tip = (cx + ux * (reach + 3.0), cy + uy * (reach + 3.0))
    tail = (cx + ux * (reach + 15.0), cy + uy * (reach + 15.0))
    role = f'view:{letter}:arrow'
    out.line(tail, tip, wide, 'cutting', role)
    arrowhead(out, tip, (-ux, -uy), role, 'cutting')
    out.text((tail[0] + ux * 3.5 - (1.2 if abs(ux) < 1e-6 else 0), tail[1] + uy * 3.5 - (1.2 if abs(uy) < 1e-6 else 0)), letter, 5.0, 'cutting', role,
             anchor='middle', bold=True)
