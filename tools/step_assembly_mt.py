"""Write the MT assembly that places every instance listed in a parts.json (from step_parts.py), using the part models in the
project's library folder: each part is built once, and each instance is that part turned (RotateSolid about an axis through the
origin, from the instance matrix) and moved (TranslateSolid).

    python tools/step_assembly_mt.py "model_library/User Library/WingBeamAssy" WingBeamAssy
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtstudio.language.mt_names import check_name, mt_name  # noqa: E402
from mtstudio.language.mt_written import check_written  # noqa: E402


def axis_angle(m):
    """Axis (unit) and angle (degrees) of a 3x3 rotation matrix; None for the identity."""
    trace = m[0][0] + m[1][1] + m[2][2]
    angle = math.acos(max(-1.0, min(1.0, (trace - 1) / 2)))
    if angle < 1e-9:
        return None
    if math.pi - angle < 1e-6:          # half turn: the axis is the column of (R + I) with the largest diagonal entry
        k = max(range(3), key=lambda i: m[i][i])
        axis = [(m[i][k] + (1 if i == k else 0)) for i in range(3)]
    else:
        axis = [m[2][1] - m[1][2], m[0][2] - m[2][0], m[1][0] - m[0][1]]
    n = math.sqrt(sum(c * c for c in axis))
    return [c / n for c in axis], math.degrees(angle)


def _number(value, digits=6):
    """A number as MT is written by hand: rounded, with no trailing zeros and no -0."""
    shown = f'{value:.{digits}f}'.rstrip('0').rstrip('.')
    return '0' if shown in {'', '-0'} else shown


def _mm(value):
    return _number(value) + ' mm'


def main(project, name):
    project = Path(project)
    check_name(name, 'class name')
    index = json.loads((project / 'reference' / 'parts.json').read_text(encoding='utf-8'))
    package = project.name
    used = sorted({instance['part'] for instance in index['instances']})
    outputs, body = [], []
    for slug in used:
        body.append(f'    module {package}.library.{slug} part_{slug};')
    seen = {}
    for instance in index['instances']:
        slug, m = instance['part'], instance['matrix']
        seen[slug] = seen.get(slug, 0) + 1
        label = mt_name(f'{slug}_{seen[slug]}', style='keep', prefix='Part', max_len=200)
        rotation = [row[:3] for row in m]
        current = f'part_{slug}.solid'
        body.append(f'    // {" ".join(str(instance["ref"]).split())}')
        turn = axis_angle(rotation)
        if turn:
            (ax, ay, az), degrees = turn
            body += [f'    module Geometry.Points.PointXYZ {label}_a(x: {_mm(ax * 100)}, y: {_mm(ay * 100)}, z: {_mm(az * 100)});',
                     f'    module Geometry.Points.PointXYZ {label}_o;',
                     f'    module Geometry.Curves.TwoPointLine {label}_axis(startPoint: {label}_o.point, endPoint: {label}_a.point);',
                     f'    module Geometry.Operations.RotateSolid {label}_turn(solid: {current}, axis: {label}_axis.line, angle: {_number(degrees)} deg);']
            current = f'{label}_turn.solid'
        shift = [m[0][3], m[1][3], m[2][3]]
        if any(abs(value) >= 5e-7 for value in shift):   # a part the file leaves where it is needs no move
            body.append(f'    module Geometry.Operations.TranslateSolid {label}(solid: {current}, dx: {_mm(shift[0])}, dy: {_mm(shift[1])}, dz: {_mm(shift[2])});')
            current = f'{label}.solid'
        outputs.append(f'    output Solid {label} source algorithm.{current};')
    summary = (f"{len(index['instances'])} parts of the {index['source']} wing beam assembly, each placed where the STEP file places it. "
               f"The {len(used)} distinct parts are rebuilt as extruded and lofted sketches in {package}/library. "
               f"{index.get('skipped_non_solid_instances', 0)} surface-only bodies (fasteners) are not included.")
    text = '\n'.join([f'MT {name} {{', '  descriptor { usage Template; }', f'  naturalLanguage {{ summary "{summary}"; }}',
                      '  methodSignature {'] + outputs + ['  }', '  configuration { }', '  algorithm {'] + body + ['  }', '}', ''])
    (project / f'{name}.mt').write_text(text, encoding='utf-8')
    check_written([project / f'{name}.mt'])
    print(f'{len(index["instances"])} instances of {len(used)} parts written to {project / (name + ".mt")}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
