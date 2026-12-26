"""Evaluators for free-form shapes: how faces meet, the tightest curve, draft, distance to another shape, and faults of the skin.

A person had Analysis > Continuity, Minimum radius, Draft analysis, Compare bodies and Geometry check; an agent that drew a mouse could ask for none of them and called a
form smooth that met at a 20 degree crease (surfacing audit, 2026-12-17). Each takes a surface as well as a body."""
from __future__ import annotations

import math

from mtstudio.harness.check_evaluators import BODY, PLANES, _mm, _parts
from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, finding, measurement, register, solid_at

DIRECTIONS = {'X': (1.0, 0.0, 0.0), 'Y': (0.0, 1.0, 0.0), 'Z': (0.0, 0.0, 1.0)}


def _joints(context, body, smooth):
    from mtstudio.kernel.geometry_surface_quality import continuity
    counts, creases, worst, jumps = {'G0': 0, 'G1': 0, 'G2': 0}, [], 0.0, 0.0
    for name, shape, mesh in _parts(context, body):
        for row in continuity(shape, angle_tolerance_deg=0.5, curvature_tolerance=0.05)['edges']:
            counts[row['class']] += 1
            middle = row['points'][len(row['points']) // 2]
            if row['class'] == 'G1':
                jumps = max(jumps, row['curvature_jump'])
            if row['class'] == 'G0' and row['max_angle_deg'] <= smooth:
                worst = max(worst, row['max_angle_deg'])
                creases.append((row['max_angle_deg'], finding(f'{name}: {row["max_angle_deg"]:.1f} degrees', f'two faces nearly run on into each other at {_mm(middle)}', solid_at(name, mesh.get('id')))))
    creases.sort(key=lambda item: -item[0])
    return [measurement('near_creases', len(creases), 'count', findings=[row for _, row in creases],
                        note=f'Edges whose two faces meet at 0.5 to {smooth:g} degrees: seldom meant, and seen at once in a shiny surface. A sharper edge is taken as drawn on purpose.'),
            measurement('worst_crease', worst, 'deg', note='the largest angle among the near creases'),
            measurement('sharp_edges', counts['G0'] - len(creases), 'count', note=f'edges sharper than {smooth:g} degrees'),
            measurement('tangent_edges', counts['G1'], 'count', note=f'G1: tangent, the curvature jumps (by up to {jumps * 100:.0f} %), as at a plain round. A highlight breaks there.' if counts['G1'] else ''),
            measurement('curvature_edges', counts['G2'], 'count', note='G2: tangent and the same curvature on both sides')]


def _radius(context, body):
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh, principal_curvatures
    best = {True: (math.inf, '', None), False: (math.inf, '', None)}      # concave, convex
    for name, shape, _ in _parts(context, body):
        def value(node):
            found = principal_curvatures(node.props, node.reversed)
            for k in found or ():
                if abs(k) > 1e-9 and 1 / abs(k) < best[k < 0][0]:
                    best[k < 0] = (1 / abs(k), name, list(node.point))
            return 0.0
        analysis_mesh(shape, value)
    out = []
    for concave, quantity, why in ((False, 'smallest_outside_radius', 'A wall set inward by more than this folds over itself there.'), (True, 'smallest_inside_radius', 'A ball cutter has to be smaller than this, and a wall set outward by more folds.')):
        radius, name, at = best[concave]
        out.append(measurement(quantity, radius if at else None, 'm', note=f'{name} at {_mm(at)}. {why}' if at else 'nothing is curved that way'))
    if all(row['value'] is None for row in out):
        raise NotApplicable('Every face is flat.')
    return [row for row in out if row['value'] is not None]


def _pull(text):
    word = str(text or 'Z').strip().upper().lstrip('+')
    sign = -1.0 if word.startswith('-') else 1.0
    if word.lstrip('-') in DIRECTIONS:
        return tuple(sign * c for c in DIRECTIONS[word.lstrip('-')])
    try:
        row = [float(part) for part in str(text).replace(',', ' ').split()]
    except ValueError:
        row = []
    size = math.sqrt(sum(c * c for c in row))
    if len(row) != 3 or size < 1e-12:
        raise ValueError('pull is X, Y, Z or three numbers such as "0 0.2 1".')
    return tuple(c / size for c in row)


def _draft(context, pull, minimum_deg, body):
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from mtstudio.kernel.geometry_part_colours import _face_area, _face_samples, _intersector, _point_normal
    from mtstudio.kernel.geometry_surface_quality import faces, size_of
    way, total, low, under, rows = _pull(pull), 0.0, 0.0, 0.0, []
    for name, shape, mesh in _parts(context, body):
        finder, size = _intersector(shape), size_of(shape)
        for number, face in enumerate(faces(shape)):
            area, flat, held, seen, least, at, at_held = _face_area(face), 0, 0, 0, 90.0, None, None
            for u, v in _face_samples(face, 6):
                point, normal = _point_normal(face, u, v)
                if normal is None:
                    continue
                seen += 1
                angle = math.degrees(math.asin(max(-1.0, min(1.0, sum(a * b for a, b in zip(normal, way))))))
                if abs(angle) < minimum_deg - 1e-6:
                    flat += 1
                    if at is None or abs(angle) < least:
                        least, at = abs(angle), point
                    continue
                side = 1.0 if angle > 0 else -1.0
                finder.Perform(gp_Lin(gp_Pnt(*point), gp_Dir(*(side * c for c in way))), size * 1e-5, size * 3)
                if finder.NbPnt():
                    held += 1
                    at_held = at_held or point
            if not seen:
                continue
            total += area
            low += area * flat / seen
            under += area * held / seen
            if held:
                rows.append((2, held / seen, finding(f'{name}, face {number}', f'{held / seen * 100:.0f} % of the face is behind other material along the pull, as at {_mm(at_held)}', solid_at(name, mesh.get('id')))))
            elif flat:
                rows.append((1, flat / seen, finding(f'{name}, face {number}', f'only {least:.2g} degrees at {_mm(at)}', solid_at(name, mesh.get('id')))))
    rows.sort(key=lambda row: (-row[0], -row[1]))
    return [measurement('area_without_draft', low, 'm2', findings=[row for kind, _, row in rows if kind == 1], note=f'{low / total * 100 if total else 0:.1f} % of the skin leans less than {minimum_deg:g} degrees along the pull'),
            measurement('undercut_area', under, 'm2', findings=[row for kind, _, row in rows if kind == 2], note='Skin that a two-part mould opening along the pull cannot let go of, either way.')]


def _distance(context, a, b):
    from mtstudio.kernel.geometry_body_checks import deviation_map
    first, second = _parts(context, a), _parts(context, b)
    if len(first) != 1 or len(second) != 1:
        raise ValueError(f'Name one body on each side; a finds {len(first)} and b finds {len(second)}.')
    (name, shape, _), (other, facing, _) = first[0], second[0]
    there, back = deviation_map(facing, shape), deviation_map(shape, facing)
    far, where = max(((value, index) for index, value in enumerate(there['mesh']['values']) if value is not None), default=(0.0, 0))
    at = there['mesh']['positions'][3 * where:3 * where + 3]
    return [measurement('largest_distance', max(there['max_m'], back['max_m']), 'm', note=f'{name} is at most {there["max_m"] * 1000:.4g} mm from {other}, at {_mm(at)}; {other} is at most {back["max_m"] * 1000:.4g} mm from {name}.'),
            measurement('mean_distance', (there['mean_m'] + back['mean_m']) / 2, 'm', note=f'measured at {there["nodes"] + back["nodes"]} points on the two skins')]


def _bumps(curvatures, ways):
    """(bumps, turns) along one comb: bumps are rises of the curvature between its ends that a fair curve would not have (a peak more than a
    tenth of the largest above the lower of its neighbouring dips), turns are places where the curve starts to bend the other way."""
    top = max(curvatures) or 1.0
    peaks, low = 0, curvatures[0]
    rising, peak = False, curvatures[0]
    for k in curvatures[1:]:
        if k > peak:
            peak, rising = k, True
        elif rising and peak - k > 0.1 * top and peak - low > 0.1 * top:
            peaks, rising, low, peak = peaks + 1, False, k, k
        elif not rising:
            low = peak = min(low, k)
    turns, last = 0, None
    for k, way in zip(curvatures, ways):
        if k < 0.02 * top:
            continue
        if last is not None and sum(a * b for a, b in zip(last, way)) < 0:
            turns += 1
        last = way
    return peaks, turns


def _comb(context, body, plane, at_mm):
    """The curvature comb as numbers: on the body's own curved edges, or on the outline a plane cuts through it."""
    from mtstudio.kernel.geometry_surface_quality import curvature_combs, smooth_section
    word = str(plane or '').strip().upper()
    if word and word not in PLANES:
        raise ValueError('plane is XY, YZ or XZ, or empty for the edges of the body.')
    rows, tightest, every = [], None, 0
    for name, shape, mesh in _parts(context, body):
        where = 'edge'
        if word:
            from OCP.Bnd import Bnd_Box
            from OCP.BRepBndLib import BRepBndLib
            box = Bnd_Box()
            BRepBndLib.Add_s(shape, box)
            normal = PLANES[word]
            middle = [(a + b) / 2 for a, b in zip(box.CornerMin().Coord(), box.CornerMax().Coord())]
            point = [m if abs(n) < .5 else (float(at_mm) / 1000 if str(at_mm).strip() else m) for m, n in zip(middle, normal)]
            shape, where = smooth_section(shape, point, normal), f'{word} section line'
        for comb in curvature_combs(shape, samples=60)['combs']:
            every += 1
            ks = comb['curvatures']
            peak = max(range(len(ks)), key=ks.__getitem__)
            at = comb['segments'][peak][0]
            bumps, turns = _bumps(ks, comb['ways'])
            if tightest is None or comb['min_radius_m'] < tightest[0]:
                tightest = (comb['min_radius_m'], name, at)
            if bumps or turns:
                said = ', '.join(part for part in (f'{bumps} bump{"s" * (bumps > 1)} in its curvature' if bumps else '', f'bends the other way {turns} time{"s" * (turns > 1)}' if turns else '') if part)
                rows.append(finding(f'{name}, {where} {comb["edge"]}', f'{comb["length_m"] * 1000:.3g} mm long, tightest radius {comb["min_radius_m"] * 1000:.3g} mm at {_mm(at)}: {said}', solid_at(name, mesh.get('id'))))
    if not every:
        raise NotApplicable('No curved line to comb' + (f': the {word} plane cuts no curved outline.' if word else ': every edge is straight.'))
    return [measurement('curved_lines', every, 'count', note=f'curved {"section lines" if word else "edges"} combed, 60 teeth each'),
            measurement('smallest_comb_radius', tightest[0], 'm', note=f'on {tightest[1]} at {_mm(tightest[2])}'),
            measurement('uneven_lines', len(rows), 'count', findings=rows, note='Lines whose comb rises and falls between its ends, or flips side. A fair line has a comb that grows and shrinks once; '
                        'a bump shows as a ripple in a shiny surface. A flip is right on an S-curve and wrong on a curve meant to bend one way.')]


def _mould(context, body):
    """The mould check's figures (Plastic > Mould check), as numbers: walls against the part's plastic rule, sink, ribs, side actions, draft."""
    from mtstudio.kernel.geometry_moldcheck import mold_report
    parts = _parts(context, body)
    rows, figures = mold_report([mesh for _, _, mesh in parts])
    place = {name: solid_at(name, mesh.get('id')) for name, _, mesh in parts}
    thin = thick = sink = rib = None
    out_band, sinks, side, draftless, said = [], [], [], [], []
    for name, f in figures.items():
        at = place.get(name)
        band = f['wall_band_mm']
        if f.get('wall_min'):
            if thin is None or f['wall_min'][0] < thin[0]:
                thin = (f['wall_min'][0], name, f['wall_min'][1])
            if thick is None or f['wall_max'][0] > thick[0]:
                thick = (f['wall_max'][0], name, f['wall_max'][1])
            if f['walls_outside']:
                out_band.append(finding(name, f'{f["walls_outside"]} of {f["wall_samples"]} wall samples outside {band[0]:g} to {band[1]:g} mm: from {f["wall_min"][0]:.2f} mm at {_mm(f["wall_min"][1])} to {f["wall_max"][0]:.2f} mm at {_mm(f["wall_max"][1])}', at))
        if f.get('sink_samples'):
            sinks.append(finding(name, f'{f["sink_samples"]} samples over {f["junction_ratio"]:g} times the typical wall of {f["typical_wall_mm"]:.2f} mm; the most is {f["sink_at"][0]:.2f} mm at {_mm(f["sink_at"][1])}', at))
        if f.get('rib_ratio') is not None and (rib is None or f['rib_ratio'] > rib[0]):
            rib = (f['rib_ratio'], name, f['rib'], f['rib_ratio_max'])
        if f['undercut_faces'] or f['side_holes']:
            side.append(finding(name, ', '.join(part for part in (f'{f["undercut_faces"]} flat faces covered along the pull' if f['undercut_faces'] else '', f'{f["side_holes"]} round faces across the pull (a hole or boss from the side)' if f['side_holes'] else '') if part), at))
        if f['no_draft_faces'] or f['low_draft_faces']:
            draftless.append(finding(name, ', '.join(part for part in (f'{f["no_draft_faces"]} side faces with no draft' if f['no_draft_faces'] else '', f'{f["low_draft_faces"]} under {f["draft_min_deg"]:g} degrees (the least {f["least_draft_deg"]:.2f})' if f['low_draft_faces'] else '') if part), at))
        if f['rule'] != 'default':
            said.append(f'{name} under rule {f["rule"]}')
    rules = ('; '.join(said) + '. ') if said else ''
    out = []
    if thin:
        out += [measurement('thinnest_wall', thin[0] / 1000, 'm', findings=out_band, note=f'{rules}on {thin[1]} at {_mm(thin[2])}. Walls are measured straight in from flat faces; curved skin is not sampled (use geometry.wall).'),
                measurement('thickest_wall', thick[0] / 1000, 'm', note=f'on {thick[1]} at {_mm(thick[2])}')]
    out += [measurement('sink_risk', len(sinks), 'count', findings=sinks, note='Parts with material much thicker than their typical wall: a boss or rib joining a wall cools slowly and sinks there.'),
            measurement('side_actions', len(side), 'count', findings=side, note='Parts that need a slide or lifter in the mould: faces held along the pull, holes from the side. surface.draft finds held curved skin too.'),
            measurement('faces_short_of_draft', len(draftless), 'count', findings=draftless, note='Parts with flat, round or conical side faces short of the draft their rule asks.')]
    if rib:
        out.append(measurement('rib_to_wall', rib[0], '', note=f'the thickest rib or web on {rib[1]} is {rib[2][0]:.2f} mm at {_mm(rib[2][1])}; over {rib[3]:g} times the wall it shows as a sink on the far side'))
    return out


STRIPS = 12      # long thin faces side by side on one body: a smooth shape built as many slices


def _faults(context, body):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mtstudio.kernel.geometry_body_checks import self_intersection
    from mtstudio.kernel.geometry_geocheck import _free_edges
    from mtstudio.kernel.geometry_part_colours import _face_area
    from mtstudio.kernel.geometry_surface_quality import faces, unique_edges
    from mtstudio.kernel.geometry_section_curves import _length
    open_, crossed, broken, strips, said = [], [], [], [], []
    for name, shape, mesh in _parts(context, body):
        place, skin = solid_at(name, mesh.get('id')), 'build' not in mesh and 'surface_spec' in mesh
        if not BRepCheck_Analyzer(shape).IsValid():
            broken.append(finding(name, 'the kernel finds a faulty face or edge: rebuild it another way', place))
        free = _free_edges(shape)
        if free:
            open_.append(finding(name, f'{free} open edges' + (': a skin, not a closed body; thicken it or stitch it with its neighbours' if skin else ': the body has holes in its skin'), place))
        if skin:
            said.append(f'{name} is a skin, not a body')
        found = self_intersection(shape)
        if found['face_pairs']:
            crossed.append(finding(name, f'{len(found["face_pairs"])} pairs of faces cross, the first near {_mm(found["face_pairs"][0]["at_m"])}', place))
        every = faces(shape)
        thin = 0
        for face in every:
            round_ = _length(face) / 2      # half the outline: the length of a long thin face
            area = _face_area(face)
            thin += area > 0 and round_ * round_ > 40 * area      # ten times as long as wide, or more
        if thin >= STRIPS and thin > len(every) / 2:
            strips.append(finding(name, f'{thin} of its {len(every)} faces are long thin strips: a smooth form made as many slices, whose edges show and cannot be rounded. Make it as one loft or patch.', place))
    return [measurement('open_edges', len(open_), 'count', findings=open_, note='Bodies or skins with open edges. ' + '; '.join(said)),
            measurement('crossing_faces', len(crossed), 'count', findings=crossed, note='Bodies whose own faces cross each other'),
            measurement('broken_shapes', len(broken), 'count', findings=broken),
            measurement('built_of_strips', len(strips), 'count', findings=strips, note='Bodies whose smooth form is made of many thin strips')]


def register_surface():
    solids = {'requires': ('model', 'solids'), 'fidelity': 0}
    number = lambda default, text: {'type': 'number', 'default': default, 'description': text}
    count = lambda quantity, text: Output(quantity, 'count', 'number', text)
    register(Evaluator('surface.joints', 'How faces meet', 'Every edge between two faces: sharp, tangent (G1) or curvature continuous (G2), and the creases that were probably meant to be smooth, with their places. Use it after a loft, blend or match, '
                       'and before calling a form smooth.',
                       (count('near_creases', 'Edges that nearly run on but do not'), Output('worst_crease', 'deg', 'number', 'The largest angle among them'), count('sharp_edges', 'Edges drawn sharp'),
                        count('tangent_edges', 'G1 edges'), count('curvature_edges', 'G2 edges')),
                       _joints, cost={'seconds': 4.0, 'money': 0.0}, args={'body': BODY, 'smooth': number(25.0, 'Edges up to this many degrees are taken as meant to be smooth')}, **solids))
    register(Evaluator('surface.radius', 'Tightest curve', 'The smallest radius on the outside and on the inside of curved faces, and where: whether a wall of a given thickness fits inside, and which cutter reaches.',
                       (Output('smallest_outside_radius', 'm', 'number', 'Tightest convex curve'), Output('smallest_inside_radius', 'm', 'number', 'Tightest hollow curve')),
                       _radius, cost={'seconds': 4.0, 'money': 0.0}, args={'body': BODY}, **solids))
    register(Evaluator('surface.draft', 'Draft and undercuts', 'Whether a moulded part comes out of a two-part mould that opens along a direction: the skin with too little draft and the skin that is held, face by face.',
                       (Output('area_without_draft', 'm2', 'number', 'Skin with less draft than asked'), Output('undercut_area', 'm2', 'number', 'Skin behind other material both ways')),
                       _draft, cost={'seconds': 5.0, 'money': 0.0}, args={'pull': {'type': 'text', 'default': 'Z', 'description': 'How the mould opens: X, Y, Z or three numbers'},
                                                                          'minimum_deg': number(1.0, 'The least draft, in degrees'), 'body': BODY}, **solids))
    register(Evaluator('surface.distance', 'Distance between two shapes', 'How far one body or surface lies from another that should match it: a scan, an older version, the form it was cut from.',
                       (Output('largest_distance', 'm', 'number', 'Furthest the two skins are apart'), Output('mean_distance', 'm', 'number', 'Mean distance')),
                       _distance, cost={'seconds': 10.0, 'money': 0.0}, args={'a': {'type': 'text', 'description': 'The first body, by name'}, 'b': {'type': 'text', 'description': 'The second body, by name'}}, **solids))
    register(Evaluator('surface.comb', 'Curvature comb', 'The curvature comb as numbers on the curved edges of a body, or on the outline a plane cuts through it: the tightest radius and where, '
                       'and the lines whose curvature has bumps or flips side, as a ripple a person sees in the comb.',
                       (count('curved_lines', 'Curved lines combed'), Output('smallest_comb_radius', 'm', 'number', 'Tightest radius on them'), count('uneven_lines', 'Lines with bumps or flips')),
                       _comb, cost={'seconds': 3.0, 'money': 0.0}, args={'body': BODY, 'plane': {'type': 'text', 'default': '', 'description': 'XY, YZ or XZ to comb a section through the body; empty for its edges'},
                                                                         'at_mm': {'type': 'text', 'default': '', 'description': 'Where the section plane is along its normal, in mm; empty for the middle of the body'}}, **solids))
    register(Evaluator('plastic.mould', 'Mould check', 'The mould check a person runs in Plastic > Mould check, as numbers: the thinnest and thickest wall against the part\'s plastic rule, '
                       'where it may sink, how thick its ribs are against the wall, which parts need a side action, and the faces short of draft. Its pull and draft come from the part\'s rule.',
                       (Output('thinnest_wall', 'm', 'number', 'Thinnest wall sampled'), Output('thickest_wall', 'm', 'number', 'Thickest wall sampled'), count('sink_risk', 'Parts that may sink'),
                        count('side_actions', 'Parts that need a side action'), count('faces_short_of_draft', 'Parts with faces short of draft'), Output('rib_to_wall', '', 'number', 'Thickest rib over the wall')),
                       _mould, cost={'seconds': 6.0, 'money': 0.0}, args={'body': BODY}, **solids))
    register(Evaluator('surface.faults', 'Faults of the skin', 'Open edges, faces that cross, broken faces, and a smooth form made of many thin strips. Says when something is a skin and not a closed body.',
                       (count('open_edges', 'Bodies or skins with open edges'), count('crossing_faces', 'Bodies whose faces cross'), count('broken_shapes', 'Bodies the kernel finds faulty'), count('built_of_strips', 'Bodies made of strips')),
                       _faults, cost={'seconds': 8.0, 'money': 0.0}, args={'body': BODY}, **solids))


register_surface()
