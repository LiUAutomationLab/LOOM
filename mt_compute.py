"""Interpreter for MT compute expressions and ordered calls to MT definitions.

This module defines language/primitive semantics. Distribution laws, coordinates,
collection wiring and component composition belong to the calling MT source.
There is no dispatch on a model/class name and no B1 station/section factory.
"""
from dataclasses import dataclass
from copy import deepcopy
import math

from point_line_evaluator import EvaluationError, LENGTH_UNITS, ANGLE_UNITS, method_operation
from mt_port_types import dimension

LIMIT = 4096
SCHEMAS = {
    'Station': {'index': 'Integer', 'position': 'Length', 'radius': 'Length', 'normal': 'List<Real>'},
    'PlanarFrame': {'origin': 'Point', 'heading': 'Angle'},
    'WingInstance': {'name': 'String', 'solid': 'Solid', 'root': 'PlanarFrame', 'tip': 'PlanarFrame', 'rootChord': 'Length', 'tipChord': 'Length'},
    'WingRibTarget': {'wing': 'String', 'count': 'Integer', 'thickness': 'Length'},
    'WingOverride': {'name': 'String', 'length': 'List<Length>', 'sweep': 'List<Angle>', 'tipChord': 'List<Length>'},
    'WingRibOverride': {'name': 'String', 'station': 'List<Real>', 'thickness': 'List<Length>'},
    'WingSettings': {'name': 'String', 'previous': 'String', 'length': 'Length', 'sweep': 'Angle',
                     'tipChord': 'Length', 'rootChord': 'Length', 'root': 'PlanarFrame'},
    'WingRibSettings': {'name': 'String', 'parent': 'String', 'station': 'Real', 'thickness': 'Length',
                        'chord': 'Length', 'section': 'PlanarFrame'},
    'Point': {'coordinates': 'List<Length>'},
    'Plane': {'origin': 'List<Length>', 'normal': 'List<Real>'},
    'Profile': {'center': 'List<Length>', 'normal': 'List<Real>', 'radius': 'Length'},
    'Line': {'startPoint':'Point','endPoint':'Point'},
    'ClosedProfile': {'points':'List<Point>'},
    'Curve': {'points':'List<Point>'},
    'SplineCurve': {'points':'List<Point>', 'controlPoints':'List<Point>'},
}

# Analytic arc records share SplineCurve's public type but have no cubic poles.
# The field is typed when present; it is not required of every curve family.
OPTIONAL_FIELDS = {'SplineCurve': {'controlPoints'}}
from mt_robot_records import ROBOT_SCHEMAS
SCHEMAS.update(ROBOT_SCHEMAS)
from mt_fixture_records import FIXTURE_SCHEMAS
SCHEMAS.update(FIXTURE_SCHEMAS)


@dataclass
class Datum:
    type: str
    value: object


_SHARED_PAYLOAD=frozenset({'vertices','triangles','native_brep'})


def input_copy(value,memo=None):
    """Copy call inputs for a callee, sharing native mesh/B-rep payloads.

    Callees add provenance to the records they receive (setdefault and
    mt_call_chain appends), so records, lists and Datum wrappers are copied as
    deepcopy would. Mesh arrays and B-rep text are read-only and are shared."""
    if memo is None:memo={}
    if isinstance(value,(str,int,float,bool,type(None))):return value
    found=memo.get(id(value))
    if found is not None:return found
    if isinstance(value,Datum):
        result=Datum(value.type,None);memo[id(value)]=result;result.value=input_copy(value.value,memo);return result
    if isinstance(value,dict):
        result={};memo[id(value)]=result
        for key,item in value.items():result[key]=item if key in _SHARED_PAYLOAD else input_copy(item,memo)
        return result
    if isinstance(value,list):
        result=[];memo[id(value)]=result;result.extend(input_copy(item,memo) for item in value);return result
    if isinstance(value,tuple):return tuple(input_copy(item,memo) for item in value)
    return deepcopy(value,memo)


def plain(value):
    if isinstance(value, Datum): return plain(value.value)
    if isinstance(value, list): return [plain(item) for item in value]
    if isinstance(value, dict): return {key: plain(item) for key, item in value.items()}
    return value


def trace_plain(value):
    """Trace contracts and provenance, without repeating native mesh payloads."""
    if isinstance(value,Datum) and value.type in {'Solid','Surface'}:
        result={key:plain(item) for key,item in value.value.items() if key not in {'vertices','triangles','native_brep','_preview_pending'}}
        result['preview_vertex_count']=len(value.value.get('vertices',[]))
        result['preview_triangle_count']=len(value.value.get('triangles',[]))
        if value.value.get('_preview_pending'):result['preview_status']='deferred'
        return result
    if isinstance(value,Datum):return trace_plain(value.value)
    if isinstance(value,list):return [trace_plain(item) for item in value]
    if isinstance(value,dict):return {key:trace_plain(item) for key,item in value.items()}
    return value


def wrap(value, kind):
    if kind.startswith('List<'):
        if not isinstance(value, list) or len(value) > LIMIT:
            raise EvaluationError(kind + ': expected bounded ordered list')
        return Datum(kind, [wrap(item, kind[5:-1]) for item in value])
    if kind in SCHEMAS:
        required = SCHEMAS[kind].keys() - OPTIONAL_FIELDS.get(kind, set())
        if not isinstance(value, dict) or not required <= value.keys():
            raise EvaluationError(kind + ': missing declared record fields')
        return Datum(kind, {key: wrap(item, SCHEMAS[kind][key]) if key in SCHEMAS[kind] else item
                            for key, item in value.items()})
    return Datum(kind, value)


def cast(value, kind):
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
    if kind == 'Boolean':
        if value.type!='Boolean' or type(value.value) is not bool:
            raise EvaluationError('Boolean requires true or false; no numeric coercion')
        return value
    if kind in SCHEMAS:
        if value.type not in {kind, 'Record'} or not isinstance(value.value, dict):
            raise EvaluationError(f'{value.type} cannot produce {kind}')
        schema = SCHEMAS[kind]
        if not schema.keys() - OPTIONAL_FIELDS.get(kind, set()) <= value.value.keys():
            raise EvaluationError(kind + ': missing declared record fields')
        fields = {key: cast(item, schema[key]) if key in schema else item for key, item in value.value.items()}
        if kind in {'Point', 'Plane', 'Profile'}:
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
            if int(number) != number: raise EvaluationError('Integer requires an integer')
            number = int(number)
        return Datum(kind, number)
    if value.type != kind: raise EvaluationError(f'{value.type} cannot produce {kind}')
    return value


class ComputeRuntime:
    def __init__(self, catalog, *, defer_solid_previews=True):
        self.catalog = catalog
        self.trace = []
        self.steps = 0
        self.context = {}
        self.indices = []
        self.call_depth = 0
        self.defer_solid_previews = defer_solid_previews
        self.validated = set()
        from mt_call_cache import CallReuse
        self.reuse=CallReuse(catalog)

    def validate_definition(self, definition):
        if definition['id'] in self.validated: return
        from mt_iteration import validate_iterations
        validate_iterations(definition,self.catalog)
        self.validated.add(definition['id'])

    def tick(self):
        self.steps += 1
        if self.steps > 200000: raise EvaluationError('MT compute evaluation exceeds the step budget')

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
                    from mt_composites import method_class
                    from mt_types import callable_type
                    try:definition=method_class(self.catalog,'.'.join(path))
                    except ValueError:pass
                    else:return self.method_value('.'.join(path),callable_type(definition))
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
            if op == '+' and a.type == b.type == 'String':
                return Datum('String', a.value + b.value)
            if op in {'==','!=','<','<=','>','>='}:
                if not (da and da==db) and not (a.type==b.type and a.type in {'Boolean','String'} and op in {'==','!='}):
                    raise EvaluationError('Comparison requires compatible numeric units or equal Boolean/String types')
                import operator
                return Datum('Boolean',{'==':operator.eq,'!=':operator.ne,'<':operator.lt,'<=':operator.le,
                                       '>':operator.gt,'>=':operator.ge}[op](a.value,b.value))
            if op=='%':
                left,right=cast(a,'Integer').value,cast(b,'Integer').value
                if right<=0:raise EvaluationError('Integer remainder requires a positive divisor')
                return Datum('Integer',left % right)
            if not da or not db: raise EvaluationError('Arithmetic requires numeric items; map lists explicitly')
            if op in {'+', '-'}:
                if da != db: raise EvaluationError('Arithmetic requires compatible units')
                result = a.value + b.value if op == '+' else a.value - b.value
                dimension_out = da
            elif op == '*':
                if da != 'scalar' and db != 'scalar': raise EvaluationError('Compound dimensions are unsupported')
                result, dimension_out = a.value * b.value, db if da == 'scalar' else da
            else:
                if b.value == 0: raise EvaluationError('MT division by zero')
                if db != 'scalar' and da != db: raise EvaluationError('Unsupported dimensional division')
                result, dimension_out = a.value / b.value, 'scalar' if da == db else da
            return Datum({'length': 'Length', 'angle': 'Angle', 'scalar': 'Real'}[dimension_out], result)
        if kind == 'call':
            return self.function(node['name'], [self.expression(item, env) for item in node['arguments']])
        raise EvaluationError('Unsupported compute expression ' + kind)

    @staticmethod
    def field(value, key):
        if not isinstance(value.value, dict) or key not in value.value:
            raise EvaluationError('Unknown MT compute field ' + key)
        return value.value[key]

    def function(self, name, args):
        """General collection/math primitives, independent of model intent."""
        if name == 'indexedName' and len(args) == 2:
            prefix = cast(args[0], 'String').value
            index = cast(args[1], 'Integer').value
            return Datum('String', f'{prefix}{index:02d}')
        if name == 'indexOf' and len(args) == 2:
            values = plain(cast(args[0], 'List<String>'))
            key = cast(args[1], 'String').value
            return Datum('Integer', values.index(key) if key in values else -1)
        if name == 'labelGeometry' and len(args) == 2:
            from mt_visibility import GEOMETRY_TYPES
            value, label = args
            if value.type not in GEOMETRY_TYPES:
                raise EvaluationError('labelGeometry requires a single geometry value')
            return Datum(value.type, {**value.value, 'label': cast(label, 'String').value})
        if name=='bind' and len(args)==2:
            from mt_types import split_type
            if not args[0].type.startswith('Method<'):raise EvaluationError('bind requires a typed MT method')
            _,types=split_type(args[0].type)
            if len(types)!=3:raise EvaluationError('bind requires item and context inputs')
            return Datum('Method<'+types[0]+','+types[2]+'>',{'method':args[0].value,'context':cast(args[1],types[1]),'context_type':types[1]})
        if name == 'invoke' and len(args) == 2:
            from mt_composites import method_class
            from mt_types import split_type
            if not args[0].type.startswith('Method<'): raise EvaluationError('invoke requires a typed MT method')
            _, types = split_type(args[0].type)
            if len(types)!=2:raise EvaluationError('Bind method context before invocation')
            selected=args[0].value; inputs={'item':cast(args[1],types[0])}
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
            return Datum('Boolean', args[0].value >= args[1].value)
        if name == 'range' and len(args) in {1, 2, 3}:
            values = [cast(item, 'Integer').value for item in args]
            if len(values) == 1: values = [0, values[0]]
            if len(values) == 2: values.append(1)
            if not values[2]: raise EvaluationError('range step must be nonzero')
            sequence = range(*values)
            if len(sequence) > LIMIT: raise EvaluationError('MT range exceeds list limit')
            return Datum('List<Integer>', [Datum('Integer', item) for item in sequence])
        if name in {'sin', 'cos'} and len(args) == 1:
            if dimension(args[0].type) != 'angle': raise EvaluationError(name + ' requires Angle units')
            return Datum('Real', getattr(math, name)(args[0].value))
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
        raise EvaluationError('Unknown MT compute function or arguments: ' + name)

    def method_value(self, class_name, expected):
        from mt_composites import method_class
        from mt_types import callable_type
        bound=class_name if isinstance(class_name,dict) else None
        definition = method_class(self.catalog,bound['method'] if bound else class_name)
        actual = callable_type(definition)
        if bound:
            from mt_types import split_type
            _,types=split_type(actual)
            if len(types)!=3 or bound.get('context_type')!=types[1]:raise EvaluationError('Invalid bound method context type')
            context=bound['context'] if isinstance(bound['context'],Datum) else wrap(bound['context'],types[1])
            bound={**bound,'context':cast(context,types[1])}
            actual='Method<'+types[0]+','+types[2]+'>'
        if actual != expected: raise EvaluationError(f'{class_name}: {actual} cannot bind to {expected}')
        from mt_collection_components import collection_callable
        if not collection_callable(definition,self.catalog): raise EvaluationError('Unsupported MT callable '+class_name)
        if definition.get('source_component_graph'):
            self.validate_definition(definition)
        return Datum(actual,bound or class_name)

    def argument(self, expression, kind, env):
        if kind == 'SplineType' and expression.get('kind') == 'ref' and expression['path'] == ['Interpolating']:
            return Datum(kind, 'Interpolating')
        if kind.startswith('Method<') and expression.get('kind') == 'ref' and expression['path'][0] not in env:
            return self.method_value('.'.join(expression['path']),kind)
        value = cast(self.expression(expression,env),kind)
        return self.method_value(value.value,kind) if kind.startswith('Method<') else value

    def call(self, definition, inputs, path, stack=(), declared_at=None):
        # Internal calls exchange exact validated solids. Only the outer call's
        # exported solids need display triangles. Keep caches in that same mode
        # so an eager reference run cannot contaminate a deferred comparison.
        self.call_depth += 1
        try:
            return self._cached_call(definition,inputs,path,stack,declared_at)
        finally:self.call_depth -= 1

    def materialize_outputs(self, value):
        from geometry_mesh import materialize_solid
        if isinstance(value,Datum):
            if value.type=='Solid':value.value=materialize_solid(value.value)
            else:self.materialize_outputs(value.value)
        elif isinstance(value,list):
            for child in value:self.materialize_outputs(child)
        elif isinstance(value,dict):
            for child in value.values():self.materialize_outputs(child)

    def _cached_call(self, definition, inputs, path, stack=(), declared_at=None):
        previous = self.context
        try:
            if definition['id'] in stack or len(stack)>=12:return self._call(definition,inputs,path,stack,declared_at)
            key=self.reuse.key(definition,inputs,path,declared_at)
            if key is not None:key=bytes([self.defer_solid_previews,self.call_depth==1])+key
            hit=self.reuse.get(key)
            if hit is not None:
                self.tick();results,trace=hit;self.trace.extend(trace)
                self.reuse.stats['reused_calls']+=1;self.reuse.stats['replayed_trace_calls']+=len(trace)
                return results
            start=len(self.trace)
            self.reuse.stats['executed_calls']+=1
            self.reuse.stats['executed_operations'][method_operation(definition)]+=1
            # Inputs are read-only values. Provenance added by a callee must
            # not mutate a caller's point/curve records through shared lists;
            # input_copy copies those records but shares mesh/B-rep payloads.
            result=self._call(definition,input_copy(inputs),path,stack,declared_at)
            if self.call_depth==1:
                self.materialize_outputs(result)
                self.trace[start]['outputs']=trace_plain(result)
            self.reuse.put(key,(result,self.trace[start:]))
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
        for name, parameter in parameters.items():
            if name in configured: continue
            if parameter.get('required'):
                continue
            if parameter.get('default') is not None:
                configured[name] = self.argument(parameter['default'],parameter['type'],{'configuration':Datum('Record',configured)})
        for key, spec in specs.items():
            if key not in bound:
                name = (spec.get('source') or '').removeprefix('configuration.')
                if name not in configured:
                    if spec.get('optional') or spec.get('minimum') == 0:continue
                    raise EvaluationError(f'{path}.{key}: unresolved value input (required binding)')
                bound[key] = cast(configured[name],spec['type'])
        for name,parameter in parameters.items():
            if name in configured and parameter.get('domain') is not None:
                bounds=cast(self.expression(parameter['domain'],{'configuration':Datum('Record',configured)}),'List<'+parameter['type']+'>')
                if len(bounds.value)!=2 or not bounds.value[0].value<=configured[name].value<=bounds.value[1].value:
                    raise EvaluationError(f'{path}.{name}: outside the declared MT domain limit')
        from mt_parameter_choices import validate_method_fields
        validate_method_fields(definition,configured,self.catalog)
        operation = method_operation(definition)
        trace_entry = {'instance_path': path, 'class': definition['mt_name'], 'source_path': definition['source_path'],
                       'operation': operation, 'inputs': trace_plain(bound), 'declared_at': declared_at}
        trace_entry.update({key: definition[key] for key in ('project_id', 'class_id', 'qualified_class') if key in definition})
        trace_entry['method_id'] = definition['id']
        self.trace.append(trace_entry)
        if definition.get('mt_body') is not None:
            if definition.get('execution_mode')=='Dataflow' or definition.get('source_component_graph') or any(row['kind'] in {'map','forEach','append','if'} for row in definition['mt_body']):
                self.validate_definition(definition)
            trace_entry['controls']=[]
            self.context['controls']=trace_entry['controls']
            env = {'inputs': Datum('Record', bound)}
            env['configuration'] = Datum('Record', {**configured, **{item['source'].removeprefix('configuration.'): bound[item['name']]
                for item in signature['value_inputs'] if item['name'] in bound and (item.get('source') or '').startswith('configuration.')}})
            from mt_component_sections import BODY_SCOPES
            scopes = {name:{} for name in BODY_SCOPES}
            env.update({key: Datum('Record', value) for key, value in scopes.items()})
            env['geometryObjects'] = env['geometry']
            from mt_dataflow import ordered_body
            self.execute(ordered_body(definition),env,scopes,definition,path,stack)
            results = {}
            for output in signature['outputs']:
                source = output.get('source')
                if not source: raise EvaluationError('MT compute output requires an explicit source')
                namespace = output.get('source_namespace', 'geometry')
                node = {'kind': 'ref', 'path': [namespace, *source.split('.')]}
                results[output['name']] = cast(self.expression(node, env), output['type'])
            from mt_visibility import apply_outputs
            apply_outputs(self,definition,results,env)
            self.provenance(results, definition, path,declared_at)
            trace_entry['outputs'] = trace_plain(results)
            return results
        if operation == 'collectionMap':
            from mt_composites import method_class
            config = definition['collection']
            target = method_class(self.catalog, config['method'])
            values = {p['name']: [] for p in target['method_signature']['outputs']}
            for index, item in enumerate(self.sequence(bound['items'])):
                arguments = {name: self.expression(node, {'item': item}) for name, node in config['per_item'].items()}
                arguments.update({name: bound[name] for name in config['capture_names']})
                child_path = f'{path}[{index}]'
                child = self.call(target, arguments, child_path, (*stack, definition['id']), declared_at)
                for name, output in child.items():
                    if output.type in {'Profile', 'Point', 'Plane'}:
                        output.value.update(source_item=plain(item), instance_path=child_path)
                    values[name].append(output)
            results = {p['name']: Datum(p['type'], values[p['name']]) for p in signature['outputs']}
        elif operation == 'collectionCount':
            results = {'count': Datum('Integer', len(self.sequence(bound['items'])))}
        elif operation == 'loftSurface':
            # The MT primitive declares ruled/solid options. Reuse the same
            # native operation as recipe evaluation inside typed MT calls.
            from geometry_backend import loft_circles
            profiles = plain(bound['profiles'])
            surface = loft_circles(profiles, **definition['geometry_options'])
            surface['profile_order'] = [p.get('id') or p.get('instance_path') or f'{path}.profiles[{i}]'
                                        for i, p in enumerate(profiles)]
            results = {'surface': Datum('Surface', surface)}
        else:
            results = self.primitive(operation, bound, path)
        results = {port['name']: cast(results[port['name']], port['type']) for port in signature['outputs']}
        from mt_visibility import apply_outputs
        apply_outputs(self,definition,results,{'inputs':Datum('Record',bound),'configuration':Datum('Record',configured)})
        self.provenance(results, definition, path,declared_at)
        trace_entry['outputs']=trace_plain(results)
        return results

    def execute(self,statements,env,scopes,definition,path,stack,local=None,current_scope=None,owned=None,loop_item=None):
        from mt_composites import method_class
        owned=set() if owned is None else owned
        from mt_component_sections import RESERVED
        reserved=RESERVED
        for statement in statements:
            self.tick();kind=statement['kind'];scope=statement.get('scope',current_scope or 'geometry')
            bindings=scopes[scope] if local is None else local
            context={**env,**scopes[scope],**bindings}
            location = statement.get('authored_at') or {'source_path': definition['source_path'], 'line': statement['line']}
            self.context.update(path=path, line=location['line'], source_path=location['source_path'],
                                symbol=scope+'.'+statement.get('id',kind))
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
                    if value.type!='Boolean' or value.value is not True:raise EvaluationError('MT compute check failed: '+statement['expression'].get('name','condition'))
                else:
                    child=method_class(self.catalog,statement['class'])
                    def call(local_env,child_path):
                        called,arguments=child,statement['bindings']
                        if child.get('generic'):
                            from mt_collection_components import specialize
                            called,arguments=specialize(child,arguments,self.catalog)
                        specs={p['name']:p['type'] for p in [*called['method_signature']['value_inputs'],*called['method_signature']['geometry_inputs']]}
                        actual={key:self.argument(item,specs[key],local_env) if key in specs else self.expression(item,local_env) for key,item in arguments.items()}
                        declaration = {'source_path': location['source_path'], 'line': location['line']}
                        if slot := statement.get('replaceable_slot'):
                            declaration['replaceable_slot'] = slot
                        result=Datum('Record',self.call(called,actual,child_path,(*stack,definition['id']),declaration))
                        if loop_item is not None:self.annotate_item(result,loop_item,child_path)
                        return result
                    child_base=path+('.collections.' if scope=='collections' else '.')+statement['id']
                    if kind=='module':bindings[statement['id']]=call(context,child_base)
                    elif kind=='map':
                        values=[]
                        for index,item in enumerate(self.sequence(self.expression(statement['sequence'],context))):
                            child_path=f'{child_base}[{index}]';result=call({**context,statement['variable']:item},child_path)
                            self.annotate_item(result,item,child_path);values.append(result)
                        bindings[statement['id']]=Datum('List<Record>',values)
                    else:raise EvaluationError('Unsupported MT statement '+kind)
                if statement.get('visibility'):
                    from mt_visibility import apply_settings
                    name=statement['id']
                    bindings[name]=apply_settings(self,bindings[name],statement['visibility'],context)
            except (ValueError,KeyError,TypeError) as exc:
                raise EvaluationError(f"{location['source_path']}:{location['line']}: {exc}") from exc

    def control_event(self,statement,path,**details):
        # Bounded diagnostics only: generated geometry remains in the ordinary call trace.
        events=self.context.get('controls',[])
        if len(events)<256:
            location = statement.get('authored_at')
            events.append({'kind':statement['kind'],'line':location['line'] if location else statement['line'],
                           **({'source_path': location['source_path']} if location else {}),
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
                if item.type in {'Profile', 'Point', 'Plane','Line','ClosedProfile','Solid','Surface','Curve','SplineCurve'}:
                    if declared_at:item.value.setdefault('authored_at',declared_at)
                    if item.type in {'Point','Line','ClosedProfile','Solid','Surface','Curve','SplineCurve'}:
                        item.value.setdefault('geometry_id',path+'.'+port+''.join(f'[{i}]' for i in indices))
                    item.value.setdefault('mt_call_chain', []).append({'source_path': definition['source_path'],
                        'instance_path': path, 'output_port': port})

    def primitive(self, operation, inputs, path):
        """Implement the same reusable point/plane/circle primitives as the legacy recipe path."""
        raw = plain(inputs)
        if operation == 'booleanDifference':
            from geometry_curves_solids import boolean_difference
            return {'solid': Datum('Solid', boolean_difference(**raw, preview=not self.defer_solid_previews))}
        if operation in {'booleanIntersectionParts','booleanDifferenceParts','solidBounds'}:
            from geometry_boolean_parts import boolean_parts, solid_bounds
            if operation == 'solidBounds':
                return {name:wrap(value,'Point') for name,value in solid_bounds(**raw).items()}
            return {'solids':wrap(boolean_parts(**raw,difference=operation=='booleanDifferenceParts',preview=not self.defer_solid_previews),'List<Solid>')}
        if operation == 'clipSolidByPlane':
            from geometry_plane_clip import clip_solid_by_plane
            return {'result':Datum('Solid',clip_solid_by_plane(**raw,preview=not self.defer_solid_previews))}
        if operation == 'closedSurfaceSolid':
            from geometry_closed_surfaces import closed_surface_solid
            return {'solid':Datum('Solid',closed_surface_solid(**raw))}
        if operation == 'placeSolidInXY':
            from geometry_mesh import place_solid_in_xy
            return {'solid': Datum('Solid', place_solid_in_xy(**raw, preview=not self.defer_solid_previews))}
        if operation == 'arcCurve':
            from geometry_splines import arc_curve
            return {'arc':wrap(arc_curve(**raw),'SplineCurve')}
        if operation == 'thickenSurface':
            from geometry_closed_surfaces import thicken_surface
            return {'solid':Datum('Solid',thicken_surface(**raw))}
        if operation == 'planarSplineFace':
            from geometry_splines import planar_spline_face
            return {'surface':Datum('Surface',planar_spline_face(**raw))}
        if operation == 'createSpline':
            from geometry_splines import native_spline
            return {'spline':wrap(native_spline(**raw),'SplineCurve')}
        if operation == 'ruledSplineSurface':
            from geometry_splines import native_ruled_surface
            return {'surface':Datum('Surface',native_ruled_surface(raw['first'],raw['second']))}
        if operation in {'interpolatingSpline','curvePoint','transformSpline','trimSpline','nativeSectionLoft','placeSolidInFrame'}:
            from geometry_curve_tools import interpolate_spline,curve_point,transform_spline,trim_spline,loft_sections,place_solid_in_frame
            function,port,kind={
                'interpolatingSpline':(interpolate_spline,'spline','SplineCurve'),
                'curvePoint':(curve_point,'point','Point'),
                'transformSpline':(transform_spline,'spline','SplineCurve'),
                'trimSpline':(trim_spline,'spline','SplineCurve'),
                'nativeSectionLoft':(loft_sections,'solid','Solid'),
                'placeSolidInFrame':(place_solid_in_frame,'solid','Solid'),
            }[operation]
            return {port:wrap(function(**raw),kind)}
        if operation in {'bezierCurve', 'bezierSurface', 'sweepSection', 'booleanUnion', 'booleanIntersection', 'scaleSolid'}:
            from geometry_control_net import bezier_curve, bezier_surface, sweep_section, boolean_union, boolean_intersection, scale_solid
            function, port, kind = {
                'bezierCurve': (bezier_curve, 'spline', 'SplineCurve'),
                'bezierSurface': (bezier_surface, 'surface', 'Surface'),
                'sweepSection': (sweep_section, 'solid', 'Solid'),
                'booleanUnion': (boolean_union, 'solid', 'Solid'),
                'booleanIntersection': (boolean_intersection, 'solid', 'Solid'),
                'scaleSolid': (scale_solid, 'solid', 'Solid'),
            }[operation]
            return {port: wrap(function(**raw), kind)}
        if operation in {'planarSurface','bilinearSurface','surfacePointNormal','interpolatedCurve'}:
            from geometry_surfaces_curves import planar_surface,bilinear_surface,sample_patch,interpolated_curve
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
            return {'plane': wrap({'origin': raw['point']['coordinates'], 'normal': [item/length for item in normal]}, 'Plane')}
        if operation == 'circleProfile':
            center, plane, radius = raw['centerPoint']['coordinates'], raw['plane'], raw['radius']
            from geometry_primitives import resolved_circle
            result = wrap(resolved_circle(center, plane['origin'], plane['normal'], radius), 'Profile')
            result.value.update(instance_path=path)
            return {'profile': result}
        if operation == 'closedPolygonProfile':
            from geometry_extrusion import closed_polygon
            return {'profile':wrap(closed_polygon(raw['points']),'ClosedProfile')}
        if operation == 'extrudeClosedProfile':
            from geometry_extrusion import extrude_polygon
            return {'solid':Datum('Solid',extrude_polygon(raw['profile'],raw['plane'],raw['distance']))}
        if operation == 'polyline':
            from geometry_curves_solids import native_polyline
            return {'curve':wrap(native_polyline(raw['points']),'Curve')}
        if operation == 'sphere':
            from geometry_curves_solids import native_sphere
            return {'solid':Datum('Solid',native_sphere(raw['center'],raw['radius']))}
        if operation == 'cylinder':
            from geometry_curves_solids import native_cylinder
            return {'solid':Datum('Solid',native_cylinder(raw['axis'],raw['radius']))}
        if operation == 'scaleLength':
            return {'scaled': Datum('Length', raw['length'] * raw['factor'])}
        raise EvaluationError('MT compute primitive is unsupported: ' + str(operation))
