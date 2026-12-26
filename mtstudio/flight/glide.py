"""A hand-thrown glider flown in the vertical plane: forward and up-down motion plus pitch, stepped through time.

The model flies along +X with Z up. Its mass, centre of mass and pitch inertia come from the solids; the wing is described by its
area, mean chord, span and neutral point (the point where the lift acts, a quarter of the mean chord behind its leading edge).

The air pushes on the wing at right angles to it. With the angle of attack a (between the wing and the oncoming air):

    normal force   N = q S * slope * sin(a)        q = 0.5 * air density * speed^2, S = wing area
    friction drag  D = q S * CD0                   along the airflow
    pitch moment   M = -N * (centre of mass - neutral point) + q S c * (CM_ELEVATOR * elevator + CMQ * pitch rate * c / (2 * speed))

`slope` is the lift-curve slope of a wing of that aspect ratio (Helmbold's formula; it tends to pi * AR / 2 for a slender wing such as a
dart). The normal force gives lift N cos(a) and drag N sin(a), which is how a thin flat plate without a rounded nose behaves, and it
falls off by itself at large angles, so a stall needs no separate rule. The elevator is the trailing edge bent up by a few degrees:
without it a nose-heavy plane has nothing to hold its nose up and simply dives.

This is a teaching model, not CFD: steady coefficients, no wind, no roll or yaw, a rigid plane. The numbers below are typical for
paper gliders (speeds of 3 to 8 m/s, glide ratios of 3 to 5).
"""
import math

AIR_DENSITY = 1.225        # kg/m3, sea level, 15 C
GRAVITY = 9.80665          # m/s2, standard gravity as in every simulation (audit SIM-025)
CD0 = 0.03                 # friction and edge drag of a folded paper wing, per wing area
CM_ELEVATOR = 0.25         # nose-up pitch moment coefficient per radian of trailing edge bent up
CMQ = -1.2                 # pitch damping of a tailless wing, per (pitch rate * chord / (2 * speed))
STEP = 0.002               # s, integration step (the pitch oscillation of a 5 g plane is about 2 Hz)
SAMPLE = 0.02              # s, spacing of the returned samples
LAUNCH = {'speed': 6.0, 'angle': 5.0, 'height': 1.6, 'elevator': 3.0, 'duration': 20.0, 'wind': 0.0}
LIMITS = {'speed': (0.5, 30.0), 'angle': (-60.0, 80.0), 'height': (0.1, 100.0), 'elevator': (-15.0, 25.0), 'duration': (1.0, 60.0), 'wind': (-10.0, 10.0)}
# wind: m/s of steady head wind along the flight (audit SIM-023); a tail wind is negative. The air moves, the ground stays: distance is over the ground.


def lift_slope(aspect_ratio):
    """Lift-curve slope per radian of a wing of this aspect ratio (Helmbold)."""
    return 2 * math.pi * aspect_ratio / (2 + math.sqrt(4 + aspect_ratio ** 2))


def _checked(plane):
    need = ('mass_kg', 'inertia_pitch_kg_m2', 'wing_area_m2', 'mean_chord_m', 'span_m', 'centre_of_mass_x_m', 'neutral_point_x_m')
    values = {}
    for key in need:
        value = plane.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError(f'The plane is missing {key}')
        values[key] = float(value)
    for key in need[:5]:
        if values[key] <= 0:
            raise ValueError(f'{key} must be above zero')
    return values


def _launch(launch):
    out = dict(LAUNCH)
    for key, value in (launch or {}).items():
        if key not in LAUNCH or value is None:
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError(f'Launch {key} must be a number')
        low, high = LIMITS[key]
        if not low <= value <= high:
            raise ValueError(f'Launch {key} must be between {low:g} and {high:g}')
        out[key] = float(value)
    return out


def trim(plane, elevator_deg):
    """The steady glide the plane settles into, if it has one: angle of attack, speed and glide ratio."""
    p = _checked(plane)
    slope = lift_slope(p['span_m'] ** 2 / p['wing_area_m2'])
    margin = p['centre_of_mass_x_m'] - p['neutral_point_x_m']
    result = {'static_margin_m': margin, 'static_margin_percent': 100 * margin / p['mean_chord_m'], 'stable': margin > 0, 'lift_slope': slope}
    if margin <= 0:
        return {**result, 'reason': 'The centre of mass is behind the neutral point, so any disturbance grows: the plane tumbles.'}
    normal = CM_ELEVATOR * math.radians(elevator_deg) * p['mean_chord_m'] / margin
    if normal <= 0:
        return {**result, 'reason': 'With no trailing edge bent up nothing holds the nose up: the plane falls like a dart.'}
    if normal >= slope:
        return {**result, 'reason': 'The elevator asks for more lift than the wing can give: the plane noses up and stalls.'}
    alpha = math.asin(normal / slope)
    lift, drag = normal * math.cos(alpha), CD0 + normal * math.sin(alpha)
    speed = math.sqrt(2 * p['mass_kg'] * GRAVITY / (AIR_DENSITY * p['wing_area_m2'] * math.hypot(lift, drag)))
    return {**result, 'alpha_deg': math.degrees(alpha), 'speed_m_s': speed, 'glide_ratio': lift / drag, 'sink_m_s': speed * drag / math.hypot(lift, drag)}


def simulate(plane, launch=None):
    """Fly the plane from a throw until it lands or the time runs out.

    launch: speed (m/s), angle (degrees above the horizon; the plane points along the throw), height (m, of the centre of mass),
    elevator (degrees of trailing edge up), duration (s, the longest flight to follow), wind (m/s of head wind; negative: tail wind).
    Returns samples [time, distance, height, pitch_deg, speed, alpha_deg] every 0.02 s and a summary."""
    p, start = _checked(plane), _launch(launch)
    mass, inertia, area, chord = p['mass_kg'], p['inertia_pitch_kg_m2'], p['wing_area_m2'], p['mean_chord_m']
    slope = lift_slope(p['span_m'] ** 2 / area)
    arm = p['centre_of_mass_x_m'] - p['neutral_point_x_m']
    elevator = CM_ELEVATOR * math.radians(start['elevator'])
    wind = start['wind']

    def rates(state):
        _x, _z, vx, vz, pitch, rate = state
        ax = vx + wind   # the plane's speed through the air: a head wind adds to it
        speed = math.hypot(ax, vz)
        if speed < 1e-9:
            return (vx, vz, 0.0, -GRAVITY, rate, 0.0)
        alpha = pitch - math.atan2(vz, ax)
        pressure = 0.5 * AIR_DENSITY * speed * speed * area
        normal = pressure * slope * math.sin(alpha)
        friction = pressure * CD0
        fx = -normal * math.sin(pitch) - friction * ax / speed
        fz = normal * math.cos(pitch) - friction * vz / speed - mass * GRAVITY
        moment = -normal * arm + pressure * chord * (elevator + CMQ * rate * chord / (2 * speed))
        return (vx, vz, fx / mass, fz / mass, rate, moment / inertia)

    def step(state, dt):
        k1 = rates(state)
        k2 = rates(tuple(s + 0.5 * dt * k for s, k in zip(state, k1)))
        k3 = rates(tuple(s + 0.5 * dt * k for s, k in zip(state, k2)))
        k4 = rates(tuple(s + dt * k for s, k in zip(state, k3)))
        return tuple(s + dt / 6 * (a + 2 * b + 2 * c + d) for s, a, b, c, d in zip(state, k1, k2, k3, k4))

    def sample(time, state):
        x, z, vx, vz, pitch, _rate = state
        alpha = (pitch - math.atan2(vz, vx + wind) + math.pi) % (2 * math.pi) - math.pi
        return [round(time, 4), round(x, 4), round(z, 4), round(math.degrees(pitch), 3), round(math.hypot(vx, vz), 4), round(math.degrees(alpha), 3)]

    angle = math.radians(start['angle'])
    state = (0.0, start['height'], start['speed'] * math.cos(angle) - wind, start['speed'] * math.sin(angle), angle, 0.0)   # thrown at `speed` through the air
    time, samples, landed = 0.0, [sample(0.0, state)], False
    every, count, steps = round(SAMPLE / STEP), 0, round(start['duration'] / STEP)
    highest, largest_alpha = state[1], 0.0
    for _ in range(steps):
        following = step(state, STEP)
        if following[1] <= 0:   # touched the ground during this step: stop where the path crosses it
            part = state[1] / (state[1] - following[1])
            state = tuple(a + part * (b - a) for a, b in zip(state, following))
            time += part * STEP
            landed = True
            break
        state, time, count = following, time + STEP, count + 1
        highest = max(highest, state[1])
        if time > 0.3:
            largest_alpha = max(largest_alpha, abs(sample(time, state)[5]))
        if count % every == 0:
            samples.append(sample(time, state))
    if samples[-1][0] != round(time, 4):
        samples.append(sample(time, state))

    steady = trim(p, start['elevator'])
    distance, loops = state[0], abs(state[4] - angle) > 2 * math.pi
    if not steady['stable'] or loops:
        verdict, why = 'tumbles', steady.get('reason') or 'The plane pitched right over.'
    elif largest_alpha > 25:
        verdict, why = 'stalls', 'The wing met the air at more than 25 degrees: it lost speed, dropped its nose and swooped. Bend the trailing edge up less, or throw more gently.'
    elif 'glide_ratio' not in steady or distance < 1.5 * start['height']:
        verdict, why = 'dives', steady.get('reason') or 'It came down steeper than a glide. Bend the trailing edge up a little more.'
    else:
        verdict, why = 'glides', 'It settled into a glide.'
    return {'launch': start, 'samples': samples, 'columns': ['time_s', 'distance_m', 'height_m', 'pitch_deg', 'speed_m_s', 'alpha_deg'],
            'summary': {'landed': landed, 'time_s': round(time, 3), 'distance_m': round(distance, 3), 'highest_m': round(highest, 3),
                        'distance_per_height': round(distance / start['height'], 2), 'landing_speed_m_s': samples[-1][4],
                        'largest_alpha_deg': round(largest_alpha, 1), 'verdict': verdict, 'why': why},
            'trim': {k: (round(v, 4) if isinstance(v, float) else v) for k, v in steady.items()}}


def _named_outputs(port_results, names):
    """Plain numbers a model publishes under these output names, wherever they sit in the evaluated ports."""
    found = {}

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in names and isinstance(value, (int, float)) and not isinstance(value, bool):
                    found.setdefault(key, float(value))
                else:
                    walk(value)
    walk(port_results or {})
    return found


def plane_from_meshes(meshes, port_results=None):
    """What the flight needs to know about an evaluated model: mass, balance and wing.

    Mass, centre of mass and pitch inertia are measured on the solids. The wing comes from the model's outputs wingArea (m2),
    meanChord (m) and neutralPoint (m along X) when it has them; otherwise it is estimated from the size of the model, and a note says so."""
    from mtstudio.kernel.geometry_analysis import mass_properties
    from mtstudio.kernel.geometry_export import _shapes
    parts, skipped = _shapes(meshes)
    if not parts:
        raise ValueError('Nothing to fly: the model produced no solids')
    report = mass_properties(parts)
    if not report['total_mass_kg'] or not report['inertia_kg_m2']:
        raise ValueError('The model has no mass. Assign a material to its parts (Paper, for a paper plane).')
    x0, y0, z0, x1, y1, z1 = report['bounds_m']
    length, span = x1 - x0, y1 - y0
    if length <= 0 or span <= 0:
        raise ValueError('The model has no wing: it needs some length along X and some span along Y')
    outputs = _named_outputs(port_results, {'wingArea', 'meanChord', 'neutralPoint'})
    notes = []
    area = outputs.get('wingArea')
    if not area or area <= 0:
        area = 0.5 * length * span
        notes.append('The model has no wingArea output, so the wing is taken as a triangle filling its length and span.')
    chord = outputs.get('meanChord')
    if not chord or chord <= 0:
        chord = area / span
    neutral = outputs.get('neutralPoint')
    if neutral is None:
        neutral = x0 + 0.5 * length
        notes.append('The model has no neutralPoint output, so the lift is taken to act at mid-length.')
    if report['parts_without_material']:
        notes.append(f"{report['parts_without_material']} part(s) without a material are left out of the mass.")
    if skipped:
        notes.append(f'{len(skipped)} solid(s) could not be measured and are ignored.')
    centre = report['centre_of_mass_m']
    return {'mass_kg': report['total_mass_kg'], 'centre_of_mass_m': list(centre), 'centre_of_mass_x_m': centre[0],
            'inertia_pitch_kg_m2': report['inertia_kg_m2'][1][1], 'wing_area_m2': area, 'mean_chord_m': chord, 'span_m': span,
            'neutral_point_x_m': neutral, 'length_m': length, 'nose_x_m': x1,
            'bodies': [mesh['id'] for mesh in meshes if mesh.get('id')], 'notes': notes}


def plane_from_model(root, source_path):
    """Evaluate the saved model at `source_path` and describe it for the flight."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    if not source_path:
        raise ValueError('Open a model first')
    result = evaluate_library_workspace(root, {'source_path': source_path})
    wireframe = result.get('wireframe', {})
    meshes = wireframe.get('meshes', [])
    if not meshes:
        raise ValueError('; '.join(result.get('warnings') or ['The model produced no geometry']))
    return plane_from_meshes(meshes, wireframe.get('port_results'))


def fly(root, payload):
    """The request behind POST /api/flight/simulate: { source_path | plane, launch }. Sending back the `plane` of an earlier answer
    skips rebuilding the model, so the launch sliders answer at once."""
    plane = payload.get('plane') if isinstance(payload.get('plane'), dict) else plane_from_model(root, payload.get('source_path') or payload.get('path'))
    return {'plane': plane, **simulate(plane, payload.get('launch'))}
