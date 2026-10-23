"""Typed scalar/ordered-list execution, shared with the existing geometry evaluator."""
import math
import re
from mt_port_types import dimension, compatible
from point_line_evaluator import Quantity, EvaluationError, method_operation

OPERATIONS = {'scaleLength', 'linearStations', 'sortStations', 'stationPairs', 'circularSections', 'loftSurface'}


def validate_value(value, kind):
    if kind.startswith('List<'):
        if not isinstance(value, list) or len(value) > 4096:
            raise EvaluationError(f'{kind}: result must be a bounded ordered list')
        for item in value:
            validate_value(item, kind[5:-1])
    elif dimension(kind):
        if type(value) not in {int, float} or not math.isfinite(value) or kind == 'Integer' and int(value) != value:
            raise EvaluationError(f'{kind}: result must be a finite typed number')
    elif kind == 'Station':
        if not isinstance(value, dict) or not {'index', 'position', 'radius', 'normal'} <= value.keys():
            raise EvaluationError('Station result needs index, position, radius and normal')
        validate_value(value['index'], 'Integer')
        validate_value(value['position'], 'Length')
        validate_value(value['radius'], 'Length')
        if value['radius'] <= 1e-7 or value['normal'] != [1.0, 0.0, 0.0]:
            raise EvaluationError('Station needs positive radius and a supported +X frame')
    elif kind == 'Profile':
        validate_value(value, 'Station')
        if not isinstance(value.get('id'), str) or value.get('center') != [value['position'], 0.0, 0.0]:
            raise EvaluationError('Profile needs a stable identity and a circular station center')
    elif kind == 'Surface':
        if not isinstance(value, dict) or value.get('status') != 'valid' or not value.get('backend'):
            raise EvaluationError('Surface needs a successful geometry-backend result')
    else:
        raise EvaluationError(f'{kind}: typed result validation is unsupported')


class ValueEvaluator:
    def __init__(self, recipe, catalog, numeric, composite_input):
        self.methods = {m['id']: m for m in recipe['methods']}
        self.definitions = {m['id']: m for m in catalog['methods']}
        self.groups = {g['method_instance_id']: g for g in recipe.get('composites', [])}
        self.numeric, self.composite_input = numeric, composite_input
        self.results, self.visiting = {}, set()
        self.points, self.curves, self.meshes = [], [], []

    def expression(self, expression, kind):
        if isinstance(expression, str):
            match = re.fullmatch(r'result\((\w+)\.(\w+)\)', expression)
            if match:
                source = self.spec(*match.groups())
                if not compatible(source['type'], kind):
                    raise EvaluationError(f"{source['type']} cannot produce {kind} (strict matching)")
                return self.output(*match.groups())
            match = re.fullmatch(r'input\((\w+)\.(\w+)\)', expression)
            if match and kind.startswith('List<'):
                return self.input(*match.groups())
        if kind.startswith('List<'):
            if not isinstance(expression, list) or len(expression) > 4096:
                raise EvaluationError(f'{kind} requires an explicit ordered list')
            return [self.expression(value, kind[5:-1]) for value in expression]
        value = self.numeric(expression, dimension(kind))
        if kind == 'Integer' and int(value) != value:
            raise EvaluationError('Integer port requires an integer')
        return int(value) if kind == 'Integer' else value

    def input(self, identifier, port):
        instance = self.methods[identifier]
        spec = next(row for row in self.definitions[instance['method_id']]['method_signature']['value_inputs'] if row['name'] == port)
        endpoint = instance.get('value_port_bindings', {}).get(port)
        if endpoint:
            source = self.spec(endpoint['instance_id'], endpoint['port_id'])
            if not compatible(source['type'], spec['type']):
                raise EvaluationError(f'{identifier}.{port}: incompatible typed value connection')
            return self.output(endpoint['instance_id'], endpoint['port_id'])
        if port not in instance.get('values', {}):
            raise EvaluationError(f'{identifier}.{port}: unresolved value input')
        return self.expression(instance['values'][port], spec['type'])

    def spec(self, identifier, port):
        from mt_method_ports import public_outputs
        instance = self.methods.get(identifier, {})
        spec = next((row for row in public_outputs(self.definitions.get(instance.get('method_id'), {}).get('method_signature', {'output': {}}))
                     if row.get('name') == port), None)
        if not spec:
            raise EvaluationError(f'Unknown public output {identifier}.{port}')
        return spec

    def scalar(self, identifier, port):
        spec = self.spec(identifier, port)
        if spec['type'].startswith('List<') or dimension(spec['type']) is None:
            raise EvaluationError('Numeric expression requires a scalar output')
        return Quantity(self.output(identifier, port), dimension(spec['type']))

    def output(self, identifier, port):
        self.spec(identifier, port)
        self.evaluate(identifier)
        if port not in self.results[identifier]:
            raise EvaluationError(f'{identifier}.{port}: output was not evaluated')
        return self.results[identifier][port]

    def evaluate(self, identifier):
        if identifier in self.results:
            return
        if identifier in self.visiting:
            raise EvaluationError(f'Cyclic value dependency at {identifier}')
        self.visiting.add(identifier)
        try:
            instance = self.methods[identifier]
            definition = self.definitions[instance['method_id']]
            operation = method_operation(definition)
            get = lambda port: self.input(identifier, port)
            if operation == 'compositePointLine':
                group = self.groups[identifier]
                values = {port: self.expression(expression, self.spec(identifier, port)['type'])
                          for port, expression in group.get('output_values', {}).items()}
            elif operation == 'scaleLength':
                values = {'scaled': get('length') * get('factor')}
            elif operation == 'linearStations':
                count, length, radius, variation = get('count'), get('length'), get('radius'), get('variation')
                if not 2 <= count <= 64 or length <= 1e-6 or radius <= 1e-7 or not 0 <= variation < 0.95:
                    raise EvaluationError('Stations need integer count 2..64, positive length/radius and variation in [0, 0.95)')
                stations = [{'index': i, 'position': length * i / (count - 1),
                             'radius': radius * (1 + variation * math.sin(2 * math.pi * i / (count - 1))),
                             'normal': [1.0, 0.0, 0.0]} for i in range(count)]
                values = {'stations': stations, 'positions': [s['position'] for s in stations],
                          'radii': [s['radius'] for s in stations], 'count': count}
            elif operation == 'stationPairs':
                positions, radii = get('positions'), get('radii')
                if len(positions) != len(radii) or not 2 <= len(positions) <= 64:
                    raise EvaluationError('StationPairs requires equal ordered list lengths, 2..64 (strict matching)')
                if any(not math.isfinite(p) for p in positions) or any(not math.isfinite(r) or r <= 1e-7 for r in radii):
                    raise EvaluationError('StationPairs needs finite positions and positive radii')
                values = {'stations': [{'index': i, 'position': p, 'radius': r, 'normal': [1.0, 0.0, 0.0]}
                                       for i, (p, r) in enumerate(zip(positions, radii))]}
            elif operation == 'sortStations':
                stations = get('stations')
                if not 2 <= len(stations) <= 64:
                    raise EvaluationError('SortStations needs 2..64 stations')
                stations = sorted(stations, key=lambda station: station['position'])
                if any(b['position'] - a['position'] <= 1e-7 for a, b in zip(stations, stations[1:])):
                    raise EvaluationError('Station positions must be distinct')
                values = {'stations': stations}
            elif operation == 'circularSections':
                profiles = []
                for station in get('stations'):
                    index = station['index']
                    profile_id = instance['output_object_id'] + f'.profiles[{index}]'
                    profile = {**station, 'id': profile_id, 'center': [station['position'], 0.0, 0.0],
                               'producer_method_instance_id': identifier, 'output_port': 'profiles',
                               'generated_index': index, 'station': station}
                    profiles.append(profile)
                    self.points.append({'id': profile_id, 'label': f'Station {index}', 'coordinates': profile['center'],
                                        'provenance': profile})
                    self.curves.append({'id': profile_id, 'source': profile_id, 'target': profile_id,
                        'points': [[station['position'], station['radius'] * math.cos(a * 2 * math.pi / 64),
                                    station['radius'] * math.sin(a * 2 * math.pi / 64)] for a in range(65)], 'provenance': profile})
                values = {'profiles': profiles}
            elif operation == 'loftSurface':
                from geometry_backend import loft_circles
                profiles = get('profiles')
                mesh = {**loft_circles(profiles), 'id': instance['output_object_id'],
                        'producer_method_instance_id': identifier, 'output_port': 'surface',
                        'profile_order': [p['id'] for p in profiles]}
                self.meshes.append(mesh)
                values = {'surface': {'id': mesh['id'], 'backend': mesh['backend'], 'status': mesh['status']}}
            else:
                raise EvaluationError(f'{operation}: typed evaluation is unsupported')
            # Public runtime results obey the declaration as well as the receiving input.
            # A library author cannot change a result type by relabelling its signature.
            from mt_port_types import is_value_type
            from mt_method_ports import public_outputs
            for spec in public_outputs(definition['method_signature']):
                if is_value_type(spec['type']) or operation == 'loftSurface':
                    if spec['name'] not in values:
                        raise EvaluationError(f"{identifier}.{spec['name']}: declared result was not produced")
                    validate_value(values[spec['name']], spec['type'])
            self.results[identifier] = values
        finally:
            self.visiting.remove(identifier)
