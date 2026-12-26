"""Interpreter for MT compute expressions and ordered calls to MT definitions.

This module defines language/primitive semantics. Distribution laws, coordinates,
collection wiring and component composition belong to the calling MT source.
There is no dispatch on a model/class name and no B1 station/section factory.
"""
import json
import re
import time
from dataclasses import dataclass
from copy import deepcopy
import math
from mtstudio.language import mt_math as MATH

from mtstudio.language.mt_port_types import TYPE_OF
from mtstudio.language.point_line_evaluator import EvaluationError, LENGTH_UNITS, ANGLE_UNITS, method_operation
from mtstudio.language.mt_port_types import SUBTYPES, dimension
from mtstudio.language.mt_call_cache import is_light, light_hit, light_is_old, remember_light   # graphics-only components (AS-030)

LIMIT = 4096
# One computation covers a whole model instance. A detailed model (a bicycle with a 110-pitch chain needs about
# 273000 steps, and a rack holding one beside twenty lighter copies about 500000) must fit; a runaway loop must still be stopped promptly.
STEP_BUDGET = 600000
# Operations that leave out an output they have no value for: a reading the pick does not have, the share of a limit when a strength is missing.
MAY_LEAVE_OUT = frozenset({'measuredValue', 'drivenSize', 'ladder', 'handrail', 'stairFlight', 'weldStrength', 'boltStrength', 'rivetStrength', 'bondStrength', 'pointStrength'})
SCHEMAS = {
    'Station': {'index': 'Integer', 'position': 'Length', 'radius': 'Length', 'normal': 'List<Real>'},
    'Point': {'coordinates': 'List<Length>'},
    'Plane': {'origin': 'List<Length>', 'normal': 'List<Real>'},
    'Profile': {'center': 'List<Length>', 'normal': 'List<Real>', 'radius': 'Length'},
    'Line': {'startPoint':'Point','endPoint':'Point'},
    'ClosedProfile': {'points':'List<Point>'},
    'Curve': {'points':'List<Point>'},
    'Port': {'coordinates': 'List<Length>', 'direction': 'List<Real>', 'size': 'Length', 'kind': 'String', 'standard': 'String', 'name': 'String', 'stub': 'Length'},
    'Cursor': {'coordinates': 'List<Length>', 'direction': 'List<Real>', 'up': 'List<Real>', 'startPort': 'Port', 'trail': 'List<Point>'},
    'Route': {'points': 'List<Point>', 'radius': 'Length', 'length': 'Length', 'standard': 'String', 'size': 'String', 'startPort': 'Port', 'endPort': 'Port'},
}


@dataclass
class Datum:
    type: str
    value: object


# A solid carries its preview mesh as two long number lists. They are built once when the solid is made and never
# changed afterwards, so copies of a solid share them: copying them at every module call took more than half the
# evaluation time of a bicycle.
from mtstudio.kernel.solid_copy import shared_keys     # a solid's mesh lists and build spec (see kernel/solid_copy.py)


# Leaves that every walker below hands back as they are: checked first, by exact type, and also before a call is made for an
# item, since most of the million nodes a bicycle's values hold are numbers and names. Anything else takes the full path.
SCALARS = frozenset({str, int, float, bool, type(None)})


def _paths(node):
    """The ref paths an expression reads (a comprehension's own variable left out)."""
    if isinstance(node, list):
        return [path for item in node for path in _paths(item)]
    if not isinstance(node, dict):
        return []
    if node.get('kind') == 'ref':
        return [node['path']]
    found = [path for key, item in node.items() if key != 'kind' for path in _paths(item)]
    if node.get('kind') == 'comprehension':
        found = [path for path in found if path[0] != node.get('variable')]
    return found


def plain(value):
    kind = type(value)
    if kind in SCALARS: return value
    if isinstance(value, Datum): return plain(value.value)
    if isinstance(value, list): return [item if type(item) in SCALARS else plain(item) for item in value]
    if isinstance(value, dict):
        shared = shared_keys(value)
        return {key: item if key in shared or type(item) in SCALARS else plain(item) for key, item in value.items()}
    return value


def copy_inputs(value):
    """deepcopy for module inputs, sharing the mesh lists of solids."""
    if type(value) in SCALARS: return value
    if isinstance(value, Datum): return Datum(value.type, copy_inputs(value.value))
    if isinstance(value, dict):
        shared = shared_keys(value)
        return {key: item if key in shared or type(item) in SCALARS else copy_inputs(item) for key, item in value.items()}
    if isinstance(value, list): return [item if type(item) in SCALARS else copy_inputs(item) for item in value]
    if isinstance(value, tuple): return tuple(copy_inputs(item) for item in value)
    if value is None or isinstance(value, (bool, int, float, str)): return value
    return deepcopy(value)


def trace_plain(value):
    """Trace contracts and provenance, without repeating native mesh payloads."""
    if type(value) in SCALARS: return value
    if isinstance(value,Datum) and value.type in {'Solid','Surface'}:
        # its build spec and face list are shared as they are (kernel.solid_copy: never written into): walking a moved part's spec, which
        # holds the specs of everything it was made from, was a tenth of rebuilding a bicycle
        result={key:item if key in TRACE_SHARED or type(item) in SCALARS else plain(item) for key,item in value.value.items() if key not in {'vertices','triangles'}}
        result['preview_vertex_count']=len(value.value.get('vertices',[]))
        result['preview_triangle_count']=len(value.value.get('triangles',[]))
        return result
    if isinstance(value,Datum):return trace_plain(value.value)
    if isinstance(value,list):return [item if type(item) in SCALARS else trace_plain(item) for item in value]
    if isinstance(value,dict):
        shared=shared_keys(value)
        return {key:item if key in shared or type(item) in SCALARS else trace_plain(item) for key,item in value.items()}
    return value


TRACE_SHARED=frozenset({'build','face_ends'})


def wrap(value, kind):
    if kind.startswith('List<'):
        if not isinstance(value, list) or len(value) > LIMIT:
            raise EvaluationError(kind + ': expected bounded ordered list')
        return Datum(kind, [wrap(item, kind[5:-1]) for item in value])
    if kind in SCHEMAS:
        if not isinstance(value, dict) or not SCHEMAS[kind].keys() <= value.keys():
            raise EvaluationError(kind + ': missing declared record fields')
        return Datum(kind, {key: wrap(item, SCHEMAS[kind][key]) if key in SCHEMAS[kind] else item
                            for key, item in value.items()})
    return Datum(kind, value)


def cast(value, kind):
    if kind == 'Text':      # Text is another name for String: a parameter declared Text takes a string and gives a string
        kind = 'String'
    # Legacy geometry.object shorthand is unambiguous only for a single public
    # result. Canonical source writes geometry.object.port explicitly.
    if value.type == 'Record' and isinstance(value.value, dict) and len(value.value) == 1:
        single = next(iter(value.value.values()))
        if isinstance(single, Datum) and single.type == kind:
            value = single
    if kind.startswith('List<'):
        if not isinstance(value.value, list) or not value.type.startswith('List<'):
            raise EvaluationError(kind + ': expected ordered list (no implicit broadcast)')
        return Datum(kind, [cast(item, kind[5:-1]) for item in value.value])
    if kind == 'Surface':
        if value.type!='Surface' or not isinstance(value.value,dict) or value.value.get('status')!='valid' or not value.value.get('backend'):
            raise EvaluationError('Surface requires a successful native geometry result')
        return value
    if kind == 'Solid':
        if value.type != 'Solid' or not isinstance(value.value,dict) or value.value.get('status')!='valid' or not value.value.get('closed'):
            raise EvaluationError('Solid requires a successful closed native geometry result')
        return value
    if kind == 'PlaneSelection' and value.type == 'String':      # "XY", "XZ" or "YZ"; the operation checks the name
        return Datum(kind, value.value)
    if kind == 'Boolean':
        if value.type!='Boolean' or type(value.value) is not bool:
            raise EvaluationError('Boolean requires true or false; no numeric coercion')
        return value
    if kind == 'Point' and value.type == 'List<Length>':   # [30, 1, 2] mm is a point: its three coordinates
        value = Datum('Record', {'coordinates': value})
    if kind in SCHEMAS:
        if value.type not in {kind, 'Record'} and (value.type, kind) not in SUBTYPES or not isinstance(value.value, dict):
            raise EvaluationError(f'{value.type} cannot produce {kind}')
        schema = SCHEMAS[kind]
        if not schema.keys() <= value.value.keys():
            raise EvaluationError(kind + ': missing declared record fields')
        fields = {key: cast(item, schema[key]) if key in schema else item for key, item in value.value.items()}
        if kind in {'Point', 'Plane', 'Profile', 'Port', 'Cursor'}:
            vector = fields.get('coordinates', fields.get('origin', fields.get('center')))
            if len(vector.value) != 3: raise EvaluationError(kind + ': requires three coordinates')
        if kind in {'Plane', 'Profile', 'Station'}:
            if len(fields['normal'].value) != 3 or sum(x*x for x in plain(fields['normal'])) < 1e-20:
                raise EvaluationError(kind + ': requires a nonzero three-component normal')
        if kind in {'Profile', 'Station'} and plain(fields['radius']) <= 1e-7:
            raise EvaluationError(kind + ': requires positive radius')
        return Datum(kind, fields)
    if dimension(kind):
        if dimension(value.type) != dimension(kind):
            raise EvaluationError(f'{value.type} cannot produce {kind}: incompatible units')
        number = value.value
        if type(number) not in {int, float} or not math.isfinite(number):
            raise EvaluationError(kind + ': requires a finite number')
        if kind == 'Integer':
            if int(number) != number: raise EvaluationError('Integer requires an integer; make a whole number of it with floor(...), ceil(...) or round(...)')
            number = int(number)
        return Datum(kind, number)
    if kind.startswith('Method<') and value.type.startswith('Method<Item,') and isinstance(value.value, dict) and 'named' in value.value:
        from mtstudio.language.mt_types import split_type      # bind(Class, {x: item}): its item is the one this method is handed
        _, wanted = split_type(kind)
        if len(wanted) == 2 and value.type == f'Method<Item,{wanted[1]}>':
            return Datum(kind, value.value)
    if value.type != kind: raise EvaluationError(f'{value.type} cannot produce {kind}')
    return value


def _refs(node, names):
    """The names an MT statement or expression reads: the first part of each reference (after a scope such as geometry.)."""
    if isinstance(node, dict):
        if node.get('kind') == 'ref' and isinstance(node.get('path'), list) and node['path']:
            path = node['path']
            from mtstudio.language.mt_component_sections import BODY_SCOPES
            names.add(path[0])
            if path[0] in {'geometryObjects', *BODY_SCOPES} and len(path) > 1: names.add(path[1])
        for value in node.values(): _refs(value, names)
    elif isinstance(node, list):
        for value in node: _refs(value, names)
    return names


def _waits_on(statement, broken):
    """The failed module a statement reads (directly or through a value made from it), else None."""
    names = _refs({key: value for key, value in statement.items() if key not in {'id', 'class', 'line', 'scope'}}, set())
    return next((broken[name] for name in sorted(names) if name in broken), None)


def _defined(statement):
    """(name, is a module) for each binding a statement makes, including those inside its loop or branch bodies."""
    if statement.get('kind') in {'let', 'module', 'map'}:
        yield statement['id'], statement['kind'] != 'let'
    for key in ('body', 'then', 'else'):
        for child in statement.get(key) or []:
            if isinstance(child, dict): yield from _defined(child)


def _unknown_broken(exc, broken):
    """The failed module behind an 'Unknown MT compute symbol X' error when X is a binding that failed, else None."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        hit = re.search(r'Unknown MT compute symbol ([A-Za-z_]\w*)', str(exc))
        if hit and hit.group(1) in broken: return broken[hit.group(1)]
        exc = exc.__cause__
    return None


def _unset_input(node, env):
    """True when an expression is just `inputs.name` (or `parameters.name`) for an optional input the call left unset."""
    path = node.get('path') if isinstance(node, dict) and node.get('kind') == 'ref' else None
    if not isinstance(path, list) or len(path) != 2 or path[0] not in ('inputs', 'configuration'):
        return False
    record = env.get(path[0])
    return isinstance(record, Datum) and isinstance(record.value, dict) and path[1] not in record.value


def _report(error, failures, blocked, runtime):
    """Put on the first failure what the whole build found: every failed module (in order) and the blocked ones."""
    error.build_failures = [getattr(item, 'failed_module', None) or {'module': None, 'class': None, 'line': statement.get('line'),
                            'source_path': None, 'text': str(item)} for statement, item in failures]
    error.module_blocked_by = dict(blocked)
    error.module_states = dict(runtime.module_states)
    error.module_timings = dict(runtime.module_timings)
    error.module_reused = dict(runtime.module_reused)


_PLANNED = {}        # id(a catalog method) -> (that method, its planned body[, the JSON of both, when guarded])
_PLANNED_LOCK = __import__('threading').Lock()
PLANNED_ENTRIES = 4096


def planned_body(definition):
    """mt_dataflow.ordered_body of a definition, kept from one evaluation to the next: a catalog method is never changed once its catalog
    is compiled, and compile_catalog hands the same records to every compile while their file is unchanged (the plans of a bicycle's
    classes were made again on every edit, 0.03 s). execute only reads the rows. MT_GUARD_SHARED=1 (the tests) checks on every use that
    neither the method nor its plan was changed (mt_call_cache.DefinitionChanged)."""
    from mtstudio.language.mt_call_cache import GUARD, DefinitionChanged
    kept = _PLANNED.get(id(definition))
    if kept is not None and kept[0] is definition:
        if GUARD and _guard_text(definition, kept[1]) != kept[2]:
            raise DefinitionChanged('a catalog method or its planned body was changed: ' + str(definition.get('id')))
        return kept[1]
    from mtstudio.language.mt_dataflow import ordered_body
    rows = ordered_body(definition)
    with _PLANNED_LOCK:
        if len(_PLANNED) >= PLANNED_ENTRIES:
            for stale in list(_PLANNED)[:PLANNED_ENTRIES // 4]:
                _PLANNED.pop(stale, None)
        _PLANNED[id(definition)] = (definition, rows, _guard_text(definition, rows)) if GUARD else (definition, rows)
    return rows


def _guard_text(definition, rows):
    return json.dumps([definition, rows], sort_keys=True, default=repr)


def _face_makers(results,path,definition,inputs,replayed=None):
    """Name the solids and surfaces a call hands back as made by it (kernel.face_provenance: which MT step made each face); a call answered
    from the reuse cache names those of the calls inside it from their replayed trace rows."""
    try:
        from mtstudio.kernel.face_provenance import register_results, register_trace
        if replayed:register_trace(replayed)
        register_results(results,path,method_operation(definition),inputs)
    except Exception:      # a help for the viewer, never a reason for a build to fail
        pass


# Operations that put a part somewhere without changing it: what they give is still that part, so it keeps the call chain of the module that
# made it (Inspect and the reply then say "saddle.shellHollow, placed by saddleMate", not just the mate). APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, gap 5.
PLACING = frozenset({'placeOnPath', 'mateFaces', 'asBuiltJoint', 'placeByMatrix', 'translateSolid', 'placeSolid', 'mateSolid', 'mateSolids',
                     'rigidJoint', 'revoluteJoint', 'sliderJoint', 'cylindricalJoint', 'ballJoint', 'planarJoint', 'pinSlotJoint', 'screwJoint',
                     'originJoint', 'explodeSolid', 'rotateSolid', 'groundMove', 'moveCopy', 'constrainSolid', 'mateSet', 'alignSolid', 'layOnFace', 'moveToTouch', 'universalJoint', 'generalJoint'})


def _carry_chain(raw, produced):
    """Give each placed solid a copy of its input's mt_call_chain (the placing module's own step is added after it, as for any module)."""
    def carry(source, target):
        if isinstance(source, dict) and isinstance(target, dict) and source.get('mt_call_chain') and not target.get('mt_call_chain'):
            target['mt_call_chain'] = [dict(link) for link in source['mt_call_chain']]
    if isinstance(produced, dict):
        if not (raw.get('copy') is True or 'matrix' in raw and raw.get('solids')):      # Move copy that keeps the original, or moves several as one body: no longer one part
            carry(raw.get('solid'), produced.get('solid'))
        sources = raw.get('solids') or raw.get('parts') or []      # parts: a Mate set's
        for port in ('solids', 'mated'):
            placed = produced.get(port)
            if isinstance(placed, list) and len(placed) == len(sources):
                for source, target in zip(sources, placed):
                    carry(source, target)


def _line_of(statement, path, exc):
    """The line a failure is on: the line of the input it is about (`a.sizeX = ...`), when it is about one, else the statement's (MT review E5)."""
    lines = statement.get('binding_lines') or {}
    port = getattr(exc, 'binding', None)
    if port is None and lines:
        about = re.match(re.escape(f"{path}.{statement['id']}.") + r'(\w+):', str(exc))
        port = about[1] if about else None
    return lines.get(port) or statement['line']


class ComputeRuntime:
    def __init__(self, catalog):
        self.catalog = catalog
        self.trace = []
        self.steps = 0
        self.context = {}
        self.indices = []
        self.validated = set()
        self._ordered = {}      # id(definition) -> (definition, its planned body): see ordered_body
        # What became of each module of the model being evaluated (its top-level module and map statements): 'built', or
        # 'failed' for the one that stopped the evaluation. A module missing here was not run. The Browser shows it.
        self.module_states = {}
        # Seconds each of those modules took (a map's calls, and a module inside a top-level loop, add up): the Code view
        # shows them so a person sees which line the build time goes to. A call the reuse cache answers costs ~0.
        self.module_timings = {}
        # Those of them that were not built now: every call was answered with what an earlier build gave (the Browser says "reused").
        self.module_reused = {}
        from mtstudio.language.mt_call_cache import CallReuse
        self.reuse=CallReuse(catalog)

    def ordered_body(self, definition):
        """mt_dataflow.ordered_body of a definition, planned once per evaluation: a class called 800 times was planned 800 times (0.45 ms
        each for a bicycle part). The plan depends only on the definition's body, which nothing changes while it is evaluated, and execute
        only reads the rows it is given."""
        kept = self._ordered.get(id(definition))
        if kept is not None and kept[0] is definition:
            return kept[1]
        rows = planned_body(definition)
        self._ordered[id(definition)] = (definition, rows)
        return rows

    def validate_definition(self, definition):
        if definition['id'] in self.validated: return
        from mtstudio.language.mt_iteration import validate_iterations
        validate_iterations(definition,self.catalog)
        self.validated.add(definition['id'])

    def tick(self):
        self.steps += 1
        if self.steps > STEP_BUDGET: raise EvaluationError('MT compute evaluation exceeds the step budget')

    def sequence(self, value):
        if not value.type.startswith('List<') or not isinstance(value.value, list) or len(value.value) > LIMIT:
            raise EvaluationError('Expected a bounded ordered list')
        return value.value

    def expression(self, node, env):
        self.tick()
        kind = node['kind']
        if kind == 'number':
            unit = node.get('unit')
            if unit in LENGTH_UNITS: return Datum('Length', node['value'] * LENGTH_UNITS[unit])
            if unit in ANGLE_UNITS: return Datum('Angle', node['value'] * ANGLE_UNITS[unit])
            return Datum('Integer' if int(node['value']) == node['value'] else 'Real', node['value'])
        if kind == 'string': return Datum('String', node['value'])
        if kind == 'boolean': return Datum('Boolean', node['value'])
        if kind == 'conditional':
            condition=cast(self.expression(node['condition'],env),'Boolean').value
            return self.expression(node['then'] if condition else node['else'],env)
        if kind == 'ref':
            path = node['path']
            if path[0] in {'geometry', 'geometryObjects'} and path[0] not in env: path = path[1:]
            if path[0] not in env:
                if len(path)>1:
                    from mtstudio.language.mt_composites import method_class
                    from mtstudio.language.mt_types import callable_type
                    try:definition=method_class(self.catalog,'.'.join(path))
                    except ValueError:pass
                    else:return self.method_value('.'.join(path),callable_type(definition))
                if len(path) == 1 and path[0] in MATH.CONSTANTS: return Datum('Real', MATH.CONSTANTS[path[0]])   # pi, tau, e: only when the model defines no such name
                raise EvaluationError('Unknown MT compute symbol ' + '.'.join(path))
            value = env[path[0]]
            for key in path[1:]: value = self.field(value, key)
            return value
        if kind == 'field': return self.field(self.expression(node['object'], env), node['field'])
        if kind == 'index':
            values = self.expression(node['object'], env)
            index = cast(self.expression(node['index'], env), 'Integer').value
            if not isinstance(values.value, list) or not 0 <= index < len(values.value):
                raise EvaluationError('MT compute index out of range')
            return values.value[index]
        if kind == 'record':
            return Datum('Record', {key: self.expression(item, env) for key, item in node['fields'].items()})
        if kind == 'list':
            values = [self.expression(item, env) for item in node['items']]
            if len(values) > LIMIT: raise EvaluationError('MT list exceeds limit')
            return Datum('List<' + (values[0].type if values else 'Unknown') + '>', values)
        if kind == 'comprehension':
            values = []
            for index, value in enumerate(self.sequence(self.expression(node['sequence'], env))):
                self.indices.append(index)
                try: values.append(self.expression(node['body'], {**env, node['variable']: value}))
                finally: self.indices.pop()
            return Datum('List<' + (values[0].type if values else 'Unknown') + '>', values)
        if kind == 'unary':
            value = self.expression(node['operand'], env)
            if node['operator']=='not':return Datum('Boolean',not cast(value,'Boolean').value)
            if not dimension(value.type): raise EvaluationError('Unary arithmetic requires a number')
            return Datum(value.type, value.value * (-1 if node['operator'] == '-' else 1))
        if kind == 'binary':
            op=node['operator']
            if op in {'and','or'}:
                left=cast(self.expression(node['left'],env),'Boolean').value
                return Datum('Boolean',left and cast(self.expression(node['right'],env),'Boolean').value if op=='and'
                             else left or cast(self.expression(node['right'],env),'Boolean').value)
            a, b = self.expression(node['left'], env), self.expression(node['right'], env)
            da, db, op = dimension(a.type), dimension(b.type), node['operator']
            if op in {'==','!=','<','<=','>','>='}:
                if not (da and da==db) and not (a.type==b.type and a.type in {'Boolean','String'} and op in {'==','!='}):
                    raise EvaluationError('Comparison requires compatible numeric units or equal Boolean/String types')
                if da:return Datum('Boolean',MATH.compare(op,a.value,b.value,da))
                return Datum('Boolean',(a.value==b.value)==(op=='=='))
            if op=='%':
                left,right=cast(a,'Integer').value,cast(b,'Integer').value
                if right<=0:raise EvaluationError('Integer remainder requires a positive divisor')
                return Datum('Integer',left % right)
            if op=='+' and a.type=='String' and b.type=='String':   # "Weld " + name: text is joined (names made in a loop)
                return Datum('String',str(a.value)+str(b.value))
            if not da or not db: raise EvaluationError('Arithmetic requires numeric items; map lists explicitly')
            if op in {'+', '-'}:
                if da != db: raise EvaluationError('Arithmetic requires compatible units')
                result = a.value + b.value if op == '+' else a.value - b.value
                dimension_out = da
            elif op == '*':
                from mtstudio.language.mt_port_types import product_dimension
                dimension_out = product_dimension('*', da, db)
                if dimension_out is None: raise EvaluationError('MT has no quantity for this product (lengths multiply up to a volume)')
                result = a.value * b.value
            else:
                if b.value == 0: raise EvaluationError('MT division by zero')
                from mtstudio.language.mt_port_types import product_dimension
                dimension_out = product_dimension('/', da, db)
                if dimension_out is None: raise EvaluationError('Unsupported dimensional division')
                result = a.value / b.value
            return Datum(TYPE_OF[dimension_out], result)
        if kind == 'call':
            if node['name'] == 'bind' and len(node['arguments']) in (2, 3) and node['arguments'][1].get('kind') == 'record':
                return self.named_bind(node['arguments'], env)
            return self.function(node['name'], [self.expression(item, env) for item in node['arguments']])
        raise EvaluationError('Unsupported compute expression ' + kind)

    # bind(Geometry.Points.PointXYZ, {x: item, y: 0 m, z: inputs.height}, point): any class as a Map's method (2026-12-21). Each input is
    # named; a binding that reads `item` is worked out again for every item, the others once, here. With several outputs the third argument
    # names the one the Map collects. The method's item type is the Map's own: it is checked when an item is handed in.
    def named_bind(self, arguments, env):
        from mtstudio.language.mt_composites import method_class
        head = arguments[0]
        if head.get('kind') != 'ref' or head['path'][0] in env:
            raise EvaluationError('bind with named inputs takes a class name first, as bind(Geometry.Points.PointXYZ, {x: item})')
        name = '.'.join(head['path'])
        try:
            definition = method_class(self.catalog, name)
        except ValueError as exc:
            raise EvaluationError(f'bind: no class {name}') from exc
        signature = definition['method_signature']
        inputs = {p['name']: p['type'] for p in [*signature['value_inputs'], *signature['geometry_inputs']]}
        outputs = {p['name']: p['type'] for p in signature['outputs']}
        unknown = [key for key in arguments[1]['fields'] if key not in inputs]
        if unknown:
            raise EvaluationError(f"bind: {name} has no input {', '.join(unknown)} (its inputs: {', '.join(inputs)})")
        if len(arguments) == 3:
            pick = arguments[2]
            output = pick['value'] if pick.get('kind') == 'string' else '.'.join(pick['path']) if pick.get('kind') == 'ref' else None
            if output not in outputs:
                raise EvaluationError(f"bind: {name} has no output {output} (its outputs: {', '.join(outputs)})")
        elif len(outputs) == 1:
            output = next(iter(outputs))
        else:
            raise EvaluationError(f"bind: {name} has the outputs {', '.join(outputs)}: name the one to collect, as bind({name}, {{...}}, {next(iter(outputs))})")
        named = {}
        for key, field in arguments[1]['fields'].items():
            roots = {ref[0] for ref in _paths(field)}
            if 'item' in roots and 'item' not in env:
                named[key] = {'per_item': field, 'reads': {root: env[root] for root in roots if root in env}}
            else:
                named[key] = cast(self.expression(field, env), inputs[key]) if not inputs[key].startswith('Method<') else self.expression(field, env)
        return Datum('Method<Item,' + outputs[output] + '>', {'method': name, 'named': named, 'output': output})

    def named_inputs(self, bound, item):
        """The inputs of a named bind for one item."""
        given = {}
        for key, value in bound['named'].items():
            given[key] = self.expression(value['per_item'], {**value['reads'], 'item': item}) if isinstance(value, dict) and 'per_item' in value else value
        return given

    @staticmethod
    def field(value, key):
        if not isinstance(value.value, dict) or key not in value.value:
            has = ', '.join(value.value) if isinstance(value.value, dict) else ''
            raise EvaluationError('Unknown MT compute field ' + key + (f' (this one has: {has})' if 0 < len(has) < 200 else ''))
        return value.value[key]

    def list_function(self, name, args):
        """concat, flatten and solidsOf (the types are checked by mt_iteration.list_kind): lists joined in order, a list of lists made one,
        every solid a module gives out, in the order it declares them."""
        if name == 'concat':
            items = []
            for arg in args:
                items.extend(self.sequence(arg) if arg.type.startswith('List<') else [arg])
        elif name == 'flatten':
            items = [item for group in self.sequence(args[0]) for item in self.sequence(group)]
        else:
            if not isinstance(args[0].value, dict):
                raise EvaluationError('solidsOf takes a module, such as solidsOf(wingbeam)')
            take, leave = [str(arg.value) for arg in args[1:]] + [''] * (3 - len(args))
            items, whole = [], None
            for key, value in args[0].value.items():
                if not isinstance(value, Datum) or not key.startswith(take) or (leave and key.startswith(leave)):
                    continue
                if key == 'parts' and value.type == 'List<Solid>':      # an assembly's own list of every solid it gives (mt_assembly_parts): by name, its outputs are chosen
                    whole = None if take or leave else value
                elif value.type == 'Solid':
                    items.append(value)
                elif value.type == 'List<Solid>':
                    items.extend(self.sequence(value))
            if whole is not None:      # counted once: the generated list repeats the outputs; an author's own `parts` may hold others
                seen = {id(item) for item in items}
                items.extend(item for item in self.sequence(whole) if id(item) not in seen)
        if len(items) > LIMIT:
            raise EvaluationError(f'{name} makes a list longer than {LIMIT}')
        return Datum('List<' + (items[0].type if items else 'Unknown') + '>', items)

    def function(self, name, args):
        """General collection/math primitives, independent of model intent."""
        if name == 'fromSketch':      # layout.points.pivot: mt_sketch_names
            from mtstudio.language.mt_sketch_names import read
            try:
                kind, found = read(plain(args[0]), *(item.value for item in args[1:]))
            except ValueError as exc:
                raise EvaluationError(str(exc)) from exc
            return wrap(found, kind)
        if name == 'namedSize':
            kind = args[1].type
            return Datum('Size', {'name': args[0].value, 'kind': 'String' if kind == 'Text' else kind if kind in ('Length', 'Angle', 'Integer', 'String') else 'Length', 'value': args[1].value})
        if name=='bind' and len(args)==2:
            from mtstudio.language.mt_types import split_type
            if not args[0].type.startswith('Method<'):raise EvaluationError('bind requires a typed MT method')
            _,types=split_type(args[0].type)
            if len(types)!=3:raise EvaluationError('bind requires item and context inputs')
            return Datum('Method<'+types[0]+','+types[2]+'>',{'method':args[0].value,'context':cast(args[1],types[1]),'context_type':types[1]})
        if name == 'invoke' and len(args) == 2:
            from mtstudio.language.mt_composites import method_class
            from mtstudio.language.mt_types import split_type
            if not args[0].type.startswith('Method<'): raise EvaluationError('invoke requires a typed MT method')
            _, types = split_type(args[0].type)
            if len(types)!=2:raise EvaluationError('Bind method context before invocation')
            selected=args[0].value; inputs={'item':cast(args[1],types[0])}
            if isinstance(selected,dict) and 'named' in selected:      # bind(Class, {x: item, ...}): any class, its inputs by name
                definition=method_class(self.catalog,selected['method'])
                suffix=''.join(f'[{i}]' for i in self.indices)
                path=self.context['path']+'.'+self.context.get('symbol','invoke')+suffix+'.invoke'
                result=self.call(definition,self.named_inputs(selected,inputs['item']),path,self.context['stack'],
                                 {'source_path':self.context['source_path'],'line':self.context.get('line',1)})[selected['output']]
                if result.type in {'Profile','Point','Plane'}:
                    result.value['source_item']=plain(args[1]);result.value['instance_path']=path
                return cast(result,types[1])
            if isinstance(selected,dict):
                inputs['context']=selected['context'];selected=selected['method']
            definition = method_class(self.catalog, selected)
            suffix = ''.join(f'[{i}]' for i in self.indices)
            path = self.context['path'] + '.' + self.context.get('symbol', 'invoke') + suffix + '.invoke'
            result = self.call(definition, inputs, path, self.context['stack'],
                               {'source_path':self.context['source_path'],'line':self.context.get('line',1)})['result']
            if result.type in {'Profile','Point','Plane'}:
                result.value['source_item'] = plain(args[1])
                result.value['instance_path'] = path
            return cast(result,types[1])
        if name == 'greaterOrEqual' and len(args) == 2:
            if not dimension(args[0].type) or dimension(args[0].type) != dimension(args[1].type):
                raise EvaluationError('greaterOrEqual requires compatible numeric dimensions')
            return Datum('Boolean', MATH.compare('>=', args[0].value, args[1].value, dimension(args[0].type)))
        if name == 'range' and len(args) in {1, 2, 3}:
            values = [cast(item, 'Integer').value for item in args]
            if len(values) == 1: values = [0, values[0]]
            if len(values) == 2: values.append(1)
            if not values[2]: raise EvaluationError('range step must be nonzero')
            sequence = range(*values)
            if len(sequence) > LIMIT: raise EvaluationError('MT range exceeds list limit')
            return Datum('List<Integer>', [Datum('Integer', item) for item in sequence])
        if name in MATH.NAMES:
            kinds = [dimension(item.type) for item in args]
            result = MATH.result_dimension(name, kinds)
            if result is None: raise EvaluationError(MATH.explain(name, kinds))
            try: value = MATH.convert(name, args[0].value, kinds[0]) if name in MATH.CONVERT else MATH.apply(name, [item.value for item in args])
            except ValueError as error: raise EvaluationError(str(error))
            return Datum(MATH.result_type(name, result), value)
        if name in {'concat', 'flatten', 'solidsOf'}:
            return self.list_function(name, args)
        if name == 'zipStrict' and len(args) >= 2:
            lists = [self.sequence(item) for item in args]
            if len({len(item) for item in lists}) != 1:
                raise EvaluationError('zipStrict requires equal ordered list lengths (strict matching)')
            return Datum('List<Tuple>', [Datum('Tuple', list(items)) for items in zip(*lists)])
        if name == 'enumerate' and len(args) == 1:
            return Datum('List<Tuple>', [Datum('Tuple', [Datum('Integer', i), item])
                                        for i, item in enumerate(self.sequence(args[0]))])
        if name == 'sortBy' and len(args) == 2 and args[1].type == 'String':
            items = self.sequence(args[0])
            keys = [self.field(item, args[1].value) for item in items]
            if any(not dimension(item.type) for item in keys) or len({dimension(item.type) for item in keys}) > 1:
                raise EvaluationError('sortBy requires compatible numeric keys')
            return Datum(args[0].type, [item for _, item in sorted(zip(keys, items), key=lambda pair: pair[0].value)])
        if name == 'distinct' and len(args) == 1:
            values = [plain(item) for item in self.sequence(args[0])]
            return Datum('Boolean', all(item != other for i, item in enumerate(values) for other in values[:i]))
        if name == 'count' and len(args) == 1:
            return Datum('Integer', len(self.sequence(args[0])))
        if name == 'contains' and len(args) == 2:   # contains(list, value): is the value one of the list (numbers, text, true/false)
            wanted = plain(args[1])
            kind = dimension(args[1].type)
            return Datum('Boolean', any(MATH.equal(item.value, wanted, kind) if kind and dimension(item.type) == kind else plain(item) == wanted
                                        for item in self.sequence(args[0])))
        if name == 'Face' and args and args[0].type == 'String':      # a face of a part by its name, Face("collar.top"): found where it is used (kernel.named_faces)
            near = [item.value for item in args[1:] if item.type != 'String']
            if len(near) not in (0, 3) or any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in near):
                raise EvaluationError('Face takes the name of a face in quotes, then optionally a point near it: Face("collar.top", 10 mm, 0 mm, 5 mm)')
            word = args[-1].value if len(args) > 1 and args[-1].type == 'String' else None
            return wrap({'coordinates': [0.0, 0.0, 0.0], 'named': str(args[0].value), **({'near': [float(item) for item in near]} if near else {}), **({'word': word} if word else {})}, 'Point')
        if name == 'Pick' and len(args) in (3, 4, 6, 7):   # a point clicked in the 3D view, written where it is used: Pick(40 mm, 10 mm, 6 mm) or with the way the face or edge pointed, Pick(40 mm, 10 mm, 6 mm, 0, 0, 1)
            face = None
            if len(args) in (4, 7):      # and the step that made the face, Pick(..., 0, 0, 1, "lid.pad"): the pick keeps to that step's face (audit AS-010); an edge, "lid.pad+lid.hole"
                if args[-1].type != 'String':
                    raise EvaluationError('Pick: the last value is the name of the face or edge, in quotes')
                face, args = str(args[-1].value), args[:-1]
            numbers = [item.value for item in args]
            if any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in numbers):
                raise EvaluationError('Pick takes numbers: three lengths, and optionally three direction numbers')
            point = {'coordinates': [float(item) for item in numbers[:3]]}   # a length with a unit is already in metres; a bare number is metres
            if len(numbers) == 6:
                x, y, z = (float(item) for item in numbers[3:])
                size = math.sqrt(x * x + y * y + z * z)
                if size < 1e-12: raise EvaluationError('Pick direction must not be zero')
                point['direction'] = [x / size, y / size, z / size]
            if face:
                point['face'] = face
            return wrap(point, 'Point')
        if name == 'specNames' and len(args) in (1, 2) and all(a.type == 'String' for a in args) and (len(args) == 1 or args[1].value == 'optional'):   # the names in a spec pack (Standard Library/Specs/<pack>.json), one source for every drop-down
            from mtstudio.kernel.geometry_pipes import spec_names
            try:
                return Datum('List<String>', [Datum('String', item) for item in spec_names(args[0].value, len(args) == 2)])
            except (ValueError, OSError) as error:
                raise EvaluationError(f'specNames: {error}')
        raise EvaluationError('Unknown MT compute function or arguments: ' + name)

    def method_value(self, class_name, expected):
        from mtstudio.language.mt_composites import method_class
        from mtstudio.language.mt_types import callable_type
        bound=class_name if isinstance(class_name,dict) else None
        if bound and 'named' in bound:      # bind(Class, {x: item, ...}): the Map's item type is taken; its result type must be the one collected
            from mtstudio.language.mt_types import split_type
            definition=method_class(self.catalog,bound['method'])
            _,wanted=split_type(expected)
            outputs={p['name']:p['type'] for p in definition['method_signature']['outputs']}
            if len(wanted)!=2 or outputs.get(bound['output'])!=wanted[1]:
                raise EvaluationError(f"{bound['method']}: its output {bound['output']} is {outputs.get(bound['output'])}, not the {wanted[-1]} this method must give")
            return Datum(expected,bound)
        definition = method_class(self.catalog,bound['method'] if bound else class_name)
        actual = callable_type(definition)
        if bound:
            from mtstudio.language.mt_types import split_type
            _,types=split_type(actual)
            if len(types)!=3 or bound.get('context_type')!=types[1]:raise EvaluationError('Invalid bound method context type')
            context=bound['context'] if isinstance(bound['context'],Datum) else wrap(bound['context'],types[1])
            bound={**bound,'context':cast(context,types[1])}
            actual='Method<'+types[0]+','+types[2]+'>'
        if actual != expected: raise EvaluationError(f'{class_name}: {actual} cannot bind to {expected}')
        from mtstudio.language.mt_collection_components import collection_callable
        if not collection_callable(definition,self.catalog): raise EvaluationError('Unsupported MT callable '+class_name)
        if definition.get('source_component_graph'):
            self.validate_definition(definition)
        return Datum(actual,bound or class_name)

    def argument(self, expression, kind, env):
        if kind.startswith('Method<') and expression.get('kind') == 'ref' and expression['path'][0] not in env:
            return self.method_value('.'.join(expression['path']),kind)
        value = cast(self.expression(expression,env),kind)
        return self.method_value(value.value,kind) if kind.startswith('Method<') else value

    def call(self, definition, inputs, path, stack=(), declared_at=None):
        previous = self.context
        try:
            if definition['id'] in stack or len(stack)>=12:return self._call(definition,inputs,path,stack,declared_at)
            version=self.reuse.fingerprint(definition) if is_light(path) else ''
            light=light_hit(path,version)     # a graphics-only component (AS-030): what it gave last, not built again
            if light is not None:
                light_is_old(path,self.reuse.key(definition,inputs,path,declared_at,True),version)      # said as a warning: it no longer fits what it reads
                self.tick();results,trace=light;self.trace.extend(trace)
                self.reuse.stats['lightweight_calls']=self.reuse.stats.get('lightweight_calls',0)+1
                _face_makers(results,path,definition,inputs,trace)
                return results
            key=self.reuse.key(definition,inputs,path,declared_at)
            mark=key or (self.reuse.key(definition,inputs,path,declared_at,True) if is_light(path) else None)
            hit=self.reuse.get(key)
            if hit is not None:
                self.tick();results,trace=hit;self.trace.extend(trace)
                self.reuse.stats['reused_calls']+=1;self.reuse.stats['replayed_trace_calls']+=len(trace)
                _face_makers(results,path,definition,inputs,trace)
                remember_light(path,results,trace,mark,version)
                return results
            start=len(self.trace)
            self.reuse.stats['executed_calls']+=1
            self.reuse.stats['executed_operations'][method_operation(definition)]+=1
            # Inputs are read-only values. Provenance added by a callee must
            # not mutate a caller's point/curve records through shared lists.
            began=time.perf_counter()
            result=self._call(definition,copy_inputs(inputs),path,stack,declared_at)
            self.reuse.put(key,(result,self.trace[start:]),(definition['id'],path),time.perf_counter()-began)
            remember_light(path,result,self.trace[start:],mark,version)
            _face_makers(result,path,definition,inputs)
            return result
        finally: self.context = previous

    def _call(self, definition, inputs, path, stack=(), declared_at=None):
        self.tick()
        if definition.get('type_parameters'): raise EvaluationError('Unbound MT type parameters: '+', '.join(definition['type_parameters']))
        if definition['id'] in stack or len(stack) >= 12:
            raise EvaluationError('Cyclic or excessively nested MT compute call')
        signature = definition['method_signature']
        specs = {item['name']: item for item in [*signature['value_inputs'], *signature['geometry_inputs']]}
        if set(inputs) - set(specs):
            raise EvaluationError(f"{path}: MT call inputs must match declaration ({', '.join(specs)})")
        bound, configured = {}, {}
        self.context = {'path':path,'stack':(*stack,definition['id']),'source_path':definition['source_path']}
        parameters = {p['id']:p for p in definition.get('configuration',[])}
        for key, value in inputs.items():
            bound[key] = self.method_value(value.value,specs[key]['type']) if specs[key]['type'].startswith('Method<') else cast(value,specs[key]['type'])
            source = specs[key].get('source') or ''
            if source.startswith('configuration.'): configured[source.split('.',1)[1]] = bound[key]
        given = set(configured)      # what the caller gave, before the defaults: `required unless solids` is settled by solids being given
        for name, parameter in parameters.items():
            if name in configured: continue
            if parameter.get('required'):
                continue
            if parameter.get('default') is not None:
                configured[name] = self.argument(parameter['default'],parameter['type'],{'configuration':Datum('Record',configured)})
        for key, spec in specs.items():
            if key not in bound:
                name = (spec.get('source') or '').removeprefix('configuration.')
                if name not in configured and parameters.get(name,{}).get('unless') in given:continue
                if name not in configured:
                    if spec.get('optional'):continue
                    raise EvaluationError(f'{path}.{key}: unresolved value input (required binding)')
                bound[key] = cast(configured[name],spec['type'])
        for name,parameter in parameters.items():
            if name in configured and parameter.get('domain') is not None:
                # a List<T> parameter's domain bounds each item (`List<Length> radii domain [1 um, 100 m]`), so the bounds are T's
                listed=parameter['type'].startswith('List<') and parameter['type'].endswith('>')
                item_type=parameter['type'][5:-1] if listed else parameter['type']
                bounds=cast(self.expression(parameter['domain'],{'configuration':Datum('Record',configured)}),'List<'+item_type+'>')
                values=[item.value for item in configured[name].value] if listed and isinstance(configured[name].value,list) else [configured[name].value]
                if item_type=='String':   # a String domain lists the allowed values: `domain ["top","bottom","both"]`
                    allowed=[item.value for item in bounds.value]
                    for value in values:
                        if value not in allowed:
                            raise EvaluationError(f'{path}.{name}: {value!r} is not one of the declared choices ({", ".join(allowed)})')
                elif len(bounds.value)!=2 or not all(MATH.compare('<=',bounds.value[0].value,value,dimension(item_type)) and MATH.compare('<=',value,bounds.value[1].value,dimension(item_type)) for value in values):
                    raise EvaluationError(f'{path}.{name}: outside the declared MT domain limit')
        operation = method_operation(definition)
        trace_entry = {'instance_path': path, 'class': definition['mt_name'], 'source_path': definition['source_path'],
                       'operation': operation, 'inputs': trace_plain(bound), 'declared_at': declared_at}
        self.trace.append(trace_entry)
        if definition.get('mt_body') is not None:
            if definition.get('execution_mode')=='Dataflow' or definition.get('source_component_graph') or any(row['kind'] in {'map','forEach','append','if'} for row in definition['mt_body']):
                self.validate_definition(definition)
            trace_entry['controls']=[]
            self.context['controls']=trace_entry['controls']
            env = {'inputs': Datum('Record', bound)}
            env['configuration'] = Datum('Record', {**configured, **{item['source'].removeprefix('configuration.'): bound[item['name']]
                for item in signature['value_inputs'] if item['name'] in bound and (item.get('source') or '').startswith('configuration.')}})
            from mtstudio.language.mt_component_sections import BODY_SCOPES
            scopes = {name:{} for name in BODY_SCOPES}
            env.update({key: Datum('Record', value) for key, value in scopes.items()})
            env['geometryObjects'] = env['geometry']
            try:self.execute(self.ordered_body(definition),env,scopes,definition,path,stack)
            except EvaluationError as error:
                if not stack and signature.get('assembly') and getattr(error,'build_failures',None):      # the parts that can be shown are (AS-082, AS-083)
                    from mtstudio.language.mt_partial_build import partial_outputs
                    made=partial_outputs(self,signature,env)
                    if made:self.provenance(made,definition,path,declared_at);error.partial_results=made
                elif not stack and getattr(error,'build_failures',None):      # a part: the bodies as they were before the failed step (SK-124)
                    from mtstudio.language.mt_partial_build import part_before
                    made,extra=part_before(self,definition,env)
                    if made:self.provenance(made,definition,path,declared_at);error.partial_results=made;error.partial_extra=extra
                raise
            results = {}
            for output in signature['outputs']:
                source = output.get('source')
                if not source: raise EvaluationError('MT compute output requires an explicit source')
                namespace = output.get('source_namespace', 'geometry')
                node = {'kind': 'ref', 'path': [namespace, *source.split('.')]}
                results[output['name']] = cast(self.expression(node, env), output['type'])
            self.provenance(results, definition, path,declared_at)
            trace_entry['outputs'] = trace_plain(results)
            return results
        if operation == 'collectionCount':
            results = {'count': Datum('Integer', len(self.sequence(bound['items'])))}
        elif operation == 'loftSurface':
            # The MT primitive declares ruled/solid options. Reuse the same
            # native operation as recipe evaluation inside typed MT calls.
            from mtstudio.kernel.geometry_backend import loft_circles
            profiles = plain(bound['profiles'])
            surface = loft_circles(profiles, **definition['geometry_options'])
            surface['profile_order'] = [p.get('id') or p.get('instance_path') or f'{path}.profiles[{i}]'
                                        for i, p in enumerate(profiles)]
            results = {'surface': Datum('Surface', surface)}
        else:
            results = self.primitive(operation, bound, path)
        # a Measured value gives only the readings its pick has (an edge has no area): a step that reads another one is told so in field()
        results = {port['name']: cast(results[port['name']], port['type']) for port in signature['outputs'] if port['name'] in results or operation not in MAY_LEAVE_OUT}
        self.provenance(results, definition, path,declared_at)
        trace_entry['outputs']=trace_plain(results)
        return results

    def execute(self,statements,env,scopes,definition,path,stack,local=None,current_scope=None,owned=None,loop_item=None):
        from mtstudio.language.mt_composites import method_class
        owned=set() if owned is None else owned
        from mtstudio.language.mt_component_sections import RESERVED
        reserved=RESERVED
        # The model's own body (not a class it calls, nor a loop or branch inside it) goes on past a failed module: the
        # modules that do not read a failed one are still built, so one build reports every independent failure, and a
        # module that reads one is not run (blocked, named once with the module it waits on). The first failure is raised.
        collect=not stack and local is None
        failures,broken,blocked=[],{},{}
        if collect:from mtstudio.language.mt_cancel import step as _progress_step
        from mtstudio.language.mt_cancel import BuildCancelled
        from mtstudio.language.mt_branches import independent_modules
        batch = {}
        for _position,statement in enumerate(statements):
            if collect:_progress_step(_position,len(statements))   # progress, and a Cancel from the user stops here (mt_cancel)
            if collect and not broken and not batch and statement['kind'] == 'module':
                batch = independent_modules(self, statements, _position, env, scopes, definition, path)
            branch = batch.pop(_position, None)
            if branch is not None:
                worker, value, seconds = branch
                name = statement['id']
                scopes[statement.get('scope', current_scope or 'geometry')][name] = value
                self.trace.extend(worker.trace)
                _face_makers({},path,definition,{},worker.trace)
                self.steps += worker.steps
                if self.steps > STEP_BUDGET:
                    raise EvaluationError('MT compute evaluation exceeds the step budget')
                self.module_states[name] = 'built'
                self.module_timings[name] = seconds
                self.module_reused[name] = not worker.reuse.stats['executed_calls']
                for key, count in worker.reuse.stats.items():
                    self.reuse.stats[key] += count
                continue
            if collect and broken and statement['kind']!='check':
                root=_waits_on(statement,broken)
                if root:
                    for name,module in _defined(statement):
                        broken.setdefault(name,root)
                        if module:blocked[name]=root
                    continue
            self.tick();kind=statement['kind'];scope=statement.get('scope',current_scope or 'geometry')
            bindings=scopes[scope] if local is None else local
            context={**env,**scopes[scope],**bindings}
            self.context.update(path=path,line=statement['line'],symbol=scope+'.'+statement.get('id',kind))
            try:
                if kind in {'let','module','map'} and statement['id'] in reserved:raise EvaluationError('Reserved MT namespace')
                if kind=='let':
                    name=statement['id']
                    if name in reserved:raise EvaluationError('Reserved MT namespace '+name)
                    value=cast(self.expression(statement['expression'],context),statement['type'])
                    bindings[name]=value
                    if value.type.startswith('List<'):owned.add(id(value))
                elif kind=='append':
                    target=self.expression(statement['target'],context)
                    if id(target) not in owned or not target.type.startswith('List<'):
                        raise EvaluationError('Append requires a locally declared list; inputs and configuration are read-only')
                    if len(target.value)>=LIMIT:raise EvaluationError('Append exceeds MT list limit')
                    target.value.append(cast(self.expression(statement['expression'],context),target.type[5:-1]))
                elif kind=='forEach':
                    if statement['variable'] in reserved:raise EvaluationError('Reserved MT loop variable')
                    items=list(self.sequence(self.expression(statement['sequence'],context)))
                    self.control_event(statement,path,iterations=len(items))
                    from mtstudio.language.mt_prefetch import prefetch_welds
                    prefetch_welds(self,statement,items,context)      # a loop of welds: its contact searches start on the native workers
                    for index,item in enumerate(items):
                        child_path=path+'.'+statement['id']+f'[{index}]'
                        self.execute(statement['body'],env,scopes,definition,child_path,stack,
                                     {**bindings,statement['variable']:item},scope,owned,item)
                elif kind=='if':
                    selected=cast(self.expression(statement['condition'],context),'Boolean').value
                    self.control_event(statement,path,branch='then' if selected else 'else')
                    self.execute(statement['then'] if selected else statement['else'],env,scopes,definition,
                                 path+'.'+statement['id']+('.then' if selected else '.else'),stack,
                                 dict(bindings),scope,set(owned),loop_item)
                elif kind=='check':
                    value=self.expression(statement['expression'],context)
                    if value.type!='Boolean' or value.value is not True:
                        tested=statement.get('text') or statement['expression'].get('name','condition')
                        raise EvaluationError('MT compute check failed: '+(f"{statement['message']} ({tested})" if statement.get('message') else tested))
                else:
                    child=method_class(self.catalog,statement['class'])
                    def call(local_env,child_path):
                        called,arguments=child,statement['bindings']
                        from mtstudio.language import mt_place   # placeDx ... placeAngle (audit AS-014): applied after the call, not inputs of it
                        arguments,place=mt_place.split(arguments,child['method_signature'])
                        if child.get('generic'):
                            from mtstudio.language.mt_collection_components import specialize
                            called,arguments=specialize(child,arguments,self.catalog)
                        if place:mt_place.check(statement['id'],statement['class'],called['method_signature'],place)
                        specs={p['name']:p['type'] for p in [*called['method_signature']['value_inputs'],*called['method_signature']['geometry_inputs']]}
                        optional={p['name'] for p in [*called['method_signature']['value_inputs'],*called['method_signature']['geometry_inputs']] if p.get('optional')}
                        # an optional input left unset, passed straight on to an optional input of a module, leaves that one unset too
                        # (Circular pattern with no axis line: CircularLayout says what to click, not "Unknown MT compute field axis")
                        actual={}
                        for key,item in arguments.items():
                            if key in optional and _unset_input(item,local_env):continue
                            try:actual[key]=self.argument(item,specs[key],local_env) if key in specs else self.expression(item,local_env)
                            except (ValueError,KeyError,TypeError) as wrong:
                                wrong.binding=key;raise      # the message gives the line of this input
                        from mtstudio.language.mt_assembly_parts import with_generated   # a sub-assembly's `parts` port (HA-07)
                        declared={'source_path':definition['source_path'],'line':statement['line']}
                        produced=self.call(called,actual,child_path,(*stack,definition['id']),declared)
                        if place:
                            produced=mt_place.move(self,produced,{key:self.argument(item,mt_place.PORTS[key],local_env) for key,item in place.items()},
                                                   called['method_signature'],child_path,(*stack,definition['id']),declared)
                        result=Datum('Record',with_generated(called['method_signature'],produced))
                        if loop_item is not None:self.annotate_item(result,loop_item,child_path)
                        return result
                    child_base=path+('.collections.' if scope=='collections' else '.')+statement['id']
                    started=time.perf_counter();made_before=self.reuse.stats['executed_calls']
                    if kind=='module':bindings[statement['id']]=call(context,child_base)
                    elif kind=='map':
                        values=[]
                        for index,item in enumerate(self.sequence(self.expression(statement['sequence'],context))):
                            child_path=f'{child_base}[{index}]';result=call({**context,statement['variable']:item},child_path)
                            self.annotate_item(result,item,child_path);values.append(result)
                        bindings[statement['id']]=Datum('List<Record>',values)
                    else:raise EvaluationError('Unsupported MT statement '+kind)
                    if not stack:
                        self.module_states[statement['id']]='built'
                        self.module_timings[statement['id']]=self.module_timings.get(statement['id'],0.0)+time.perf_counter()-started
                        self.module_reused[statement['id']]=self.module_reused.get(statement['id'],True) and self.reuse.stats['executed_calls']==made_before
            except (ValueError,KeyError,TypeError) as exc:
                if isinstance(exc, BuildCancelled):
                    raise
                if not stack and kind in {'module','map'}:self.module_states[statement['id']]='failed'
                # a branch adds nothing to a place in the same file: `else if` named the file once per level (a loop's line stays: tutorial 4 reads it)
                placed=kind=='if' and re.match(re.escape(definition['source_path'])+r':\d+: ',str(exc))
                error=EvaluationError(str(exc) if placed else f"{definition['source_path']}:{_line_of(statement,path,exc)}: {exc}")
                # the model's module that failed, for the report: this statement, or the one inside a loop or branch of it
                inner=getattr(exc,'failed_module',None)
                if not stack and (inner or kind in {'module','map'}):
                    error.failed_module=inner or {'module':statement['id'],'class':statement['class'],'line':statement['line'],
                        'source_path':definition['source_path'],'text':str(error)}
                if not stack:error.module_states=dict(self.module_states);error.module_timings=dict(self.module_timings);error.module_reused=dict(self.module_reused)
                waits=_unknown_broken(exc,broken) if collect else None
                if waits:
                    # it read a failed module in a way the static look missed (the symbol was never bound): blocked, not failed
                    for name,module in _defined(statement):
                        broken.setdefault(name,waits)
                        if module:blocked[name]=waits;self.module_states.pop(name,None)
                    continue
                if not collect or kind=='check' or 'step budget' in str(exc):
                    if not failures:raise error from exc
                    # a failed check or the step budget stops the build; the first failure stays the error
                    failures.append((statement,error));_report(failures[0][1],failures,blocked,self)
                    raise failures[0][1]
                failures.append((statement,error))
                if definition['method_signature'].get('assembly'):      # a mate that fails leaves its part where it was (AS-082)
                    from mtstudio.language.mt_partial_build import left_in_place
                    kept=left_in_place(self,statement,context)
                    if kept is not None:bindings[statement['id']]=kept;continue
                failed=error.failed_module['module'] if getattr(error,'failed_module',None) else statement.get('id',kind)
                for name,_module in _defined(statement):broken.setdefault(name,failed)
        if failures:
            first=failures[0][1]
            _report(first,failures,blocked,self)
            raise first

    def control_event(self,statement,path,**details):
        # Bounded diagnostics only: generated geometry remains in the ordinary call trace.
        events=self.context.get('controls',[])
        if len(events)<256:
            events.append({'kind':statement['kind'],'line':statement['line'],
                           'instance_path':path+'.'+statement['id'],**details})

    @staticmethod
    def annotate_item(value,item,path):
        if value.type in {'Point','Plane','Profile','Line','ClosedProfile','Solid','Surface','Curve'}:
            value.value.setdefault('source_item',plain(item));value.value.setdefault('source_item_type',item.type)
            value.value.setdefault('instance_path',path)
        if value.type.startswith('List<'):
            for child in value.value:ComputeRuntime.annotate_item(child,item,path)
        elif isinstance(value.value,dict):
            for child in value.value.values():
                if isinstance(child,Datum):ComputeRuntime.annotate_item(child,item,path)

    @staticmethod
    def provenance(results, definition, path,declared_at=None):
        for port, value in results.items():
            def leaves(item,indices=()):
                if item.type.startswith('List<'):
                    for index,child in enumerate(item.value):yield from leaves(child,(*indices,index))
                else:yield item,indices
            items=leaves(value)
            for item,indices in items:
                if item.type in {'Profile', 'Point', 'Plane','Line','ClosedProfile','Solid','Surface','Curve'}:
                    if declared_at:item.value.setdefault('authored_at',declared_at)
                    if item.type in {'Point','Line','ClosedProfile','Solid','Surface','Curve'}:
                        item.value.setdefault('geometry_id',path+'.'+port+''.join(f'[{i}]' for i in indices))
                    item.value.setdefault('mt_call_chain', []).append({'source_path': definition['source_path'],
                        'instance_path': path, 'output_port': port})

    def primitive(self, operation, inputs, path):
        """Implement the same reusable point/plane/circle primitives as the legacy recipe path."""
        raw = plain(inputs)
        if operation in {'extrudeClosedProfile','planarSurface'}:   # a sketch of open lines only says so, as the kernel operations do (run_kernel)
            from mtstudio.kernel.geometry_kernel import _closed_profile
            _closed_profile(raw.get('profile'), 'extrude' if operation == 'extrudeClosedProfile' else 'fill')
        if operation in {'planarSurface','bilinearSurface','surfacePointNormal','interpolatedCurve'}:
            from mtstudio.kernel.geometry_surfaces_curves import planar_surface,bilinear_surface,sample_patch,interpolated_curve
            if operation=='planarSurface':return {'surface':Datum('Surface',planar_surface(raw['profile']))}
            if operation=='bilinearSurface':return {'surface':Datum('Surface',bilinear_surface(*(raw[p] for p in ['p00','p10','p01','p11'])))}
            if operation=='surfacePointNormal':
                result=sample_patch(raw['surface'],raw['u'],raw['v'])
                return {'point':wrap(result['point'],'Point'),'normal':wrap(result['normal'],'List<Real>')}
            return {'curve':wrap(interpolated_curve(raw['points']),'Curve')}
        numeric = {
            'addReal': ('sum', 'Real', lambda: raw['left'] + raw['right']),
            'multiplyReal': ('product', 'Real', lambda: raw['left'] * raw['right']),
            'subtractInteger': ('difference', 'Integer', lambda: raw['left'] - raw['right']),
            'divideInteger': ('quotient', 'Real', lambda: raw['numerator'] / raw['denominator']),
            'scaleAngle': ('scaled', 'Angle', lambda: raw['angle'] * raw['factor']),
            'sine': ('value', 'Real', lambda: math.sin(raw['angle'])),
        }
        if operation in numeric:
            name, kind, calculate = numeric[operation]
            try: return {name: cast(Datum(kind, calculate()), kind)}
            except ZeroDivisionError as exc: raise EvaluationError('Division by zero') from exc
        if operation == 'pointXYZ':
            return {'point': wrap({'coordinates': [raw[axis] for axis in 'xyz']}, 'Point')}
        if operation=='lineBetweenPoints':
            if math.dist(raw['startPoint']['coordinates'],raw['endPoint']['coordinates'])<1e-10:
                raise EvaluationError('Line endpoints must be distinct')
            return {'line':wrap({'startPoint':raw['startPoint'],'endPoint':raw['endPoint']},'Line')}
        if operation == 'pointOffset':
            return {'point': wrap({'coordinates': [raw['referencePoint']['coordinates'][i] + raw[key]
                                                   for i, key in enumerate(('dx', 'dy', 'dz'))]}, 'Point')}
        if operation == 'planeThroughPointNormal':
            normal = [raw[axis] for axis in ('nx', 'ny', 'nz')]
            length = math.sqrt(sum(item*item for item in normal))
            if length < 1e-10: raise EvaluationError('Plane requires nonzero normal')
            made = wrap({'origin': raw['point']['coordinates'], 'normal': [item/length for item in normal], 'owner': path}, 'Plane')      # who made it: a plane something reads stops being drawn
            return {'plane': made}
        if operation == 'circleProfile':
            center, plane, radius = raw['centerPoint']['coordinates'], raw['plane'], raw['radius']
            from mtstudio.kernel.geometry_primitives import resolved_circle
            result = wrap(resolved_circle(center, plane['origin'], plane['normal'], radius), 'Profile')
            result.value.update(instance_path=path)
            return {'profile': result}
        if operation == 'closedPolygonProfile':
            from mtstudio.kernel.geometry_extrusion import closed_polygon
            return {'profile':wrap(closed_polygon(raw['points'],raw.get('cornerRadius') or 0.0,raw.get('cornerSegments') or 8),'ClosedProfile')}
        if operation == 'extrudeClosedProfile':
            from mtstudio.kernel.geometry_extrusion import extrude_polygon
            from mtstudio.kernel.geometry_upto import flag
            distance = -raw['distance'] if flag(raw.get('flip')) else raw['distance']   # flip: the other way along the plane normal
            from mtstudio.kernel.geometry_feature_options import apply_operation, start_offset   # startOffset and operation: P11 options
            if raw.get('fromPlane'):
                from mtstudio.kernel.geometry_model_options import extrude_from_plane
                if len(raw['fromPlane']) != 1:
                    raise ValueError('Choose one start plane for the extrusion')
                made = extrude_from_plane(raw['profile'], raw['plane'], raw['fromPlane'][0], distance)
            elif 'loops' in raw['profile']:   # a sketch: true arcs and splines, not a polygon
                from mtstudio.kernel.geometry_kernel import sketch_extrude
                made = sketch_extrude(raw['profile'],raw['plane'],distance)
            else:
                made = extrude_polygon(raw['profile'],raw['plane'],distance)
            return {'solid':Datum('Solid',apply_operation(start_offset(made,raw,raw['plane']['normal']),raw,'Extrude'))}
        if operation == 'polyline':
            from mtstudio.kernel.geometry_curves_solids import native_polyline
            return {'curve':wrap(native_polyline(raw['points']),'Curve')}
        if operation == 'sphere':
            from mtstudio.kernel.geometry_curves_solids import native_sphere
            from mtstudio.kernel.geometry_feature_options import apply_operation, diameter_of
            return {'solid':Datum('Solid',apply_operation(native_sphere(raw['center'],diameter_of(raw)),raw,'Sphere'))}
        if operation == 'cylinder':
            from mtstudio.kernel.geometry_curves_solids import native_cylinder
            from mtstudio.kernel.geometry_feature_options import apply_operation, diameter_of
            from mtstudio.kernel.geometry_axis_pick import cylinder_radius, placed_axis_and_radius   # the axis line, or a click on a round face or an edge (axisAt), with a height; radius 0: the clicked face's
            axis,picked=placed_axis_and_radius(raw)
            return {'solid':Datum('Solid',apply_operation(native_cylinder(axis,cylinder_radius(raw,picked)),raw,'Cylinder'))}
        if operation == 'scaleLength':
            return {'scaled': Datum('Length', raw['length'] * raw['factor'])}
        from mtstudio.kernel.geometry_kernel import NATIVE_CONTRACTS as KERNEL_CONTRACTS, OPERATION_NAMES, run_kernel
        from mtstudio.studio import load_progress
        if operation in OPERATION_NAMES:
            outputs = KERNEL_CONTRACTS[operation][1]
            produced = run_kernel(operation, raw)
            if operation in PLACING:
                _carry_chain(raw, produced)
            load_progress.tick()
            if set(outputs) != {'solid'}:      # planes and sketches remember who made them, so a used one can stop being drawn
                for value in produced.values():
                    if isinstance(value, dict):   # a list of solids (frame members) has no single owner
                        value['owner'] = path
            undeclared = sorted(set(produced) - set(outputs))
            if undeclared:   # the kernel made a value its class does not declare (ReferenceSketch's lines, 2026-12-10): said as that, not as a bare KeyError 'lines'
                raise EvaluationError(f"operation {operation} made {', '.join(undeclared)}, which its class does not declare as an output (outputs: {', '.join(outputs)})")
            return {name: Datum('Solid', value) if outputs[name] == 'Solid' else wrap(value, outputs[name]) for name, value in produced.items()}
        raise EvaluationError('MT compute primitive is unsupported: ' + str(operation))
