"""Expand authored MT point/line composites using immutable catalog snapshots."""
from __future__ import annotations

import copy
import functools
from pathlib import Path

from mtstudio.language.kg2_methods import OUTPUT_TYPE_COMPATIBILITY
from mtstudio.language.mt_descriptor import DescriptorError, literal, qualified_name, reference


def check_binding_ports(statement, class_name, available, signature=None):
    """A binding to a port the module's class does not have is a typing mistake: say which module, which line, and what it does take.
    placeDx, placeDy, placeDz and placeAngle (mt_place, audit AS-014) are allowed on a module whose class (`signature`) makes a solid."""
    import difflib
    from mtstudio.language import mt_place
    for port in statement.get('bindings', {}):
        if port in available: continue
        if mt_place.is_place_port(port):
            if mt_place.placeable(signature): continue
            raise DescriptorError(f"Line {statement.get('line', '?')}: " + mt_place.refusal(statement.get('id', '?'), class_name, port))
        near = difflib.get_close_matches(port, sorted(available), 1)
        raise DescriptorError(f"Line {statement.get('line', '?')}: module {statement.get('id', '?')} ({class_name}) has no input '{port}'"
                              + (f". Did you mean '{near[0]}'?" if near else '') + f" Inputs: {', '.join(sorted(available)) or 'none'}")


class _Index(dict):
    """class name -> methods, plus how many methods the catalog had when it was built."""
    length = -1


_INDEXES = {}   # id(catalog['methods']) -> (that list, its index): a few catalogs, the ones requests are working on
_INDEX_LOCK = __import__('threading').Lock()


def catalog_index(catalog):
    """The index of a catalog, built once while the catalog is in use. The methods list only grows (specialisations, class inputs), so an
    index built for a different length is rebuilt; nothing changes the name of a method once the catalog is compiled."""
    methods = catalog.get('methods', [])
    with _INDEX_LOCK:
        entry = _INDEXES.get(id(methods))
        if entry is not None and entry[0] is methods and entry[1].length == len(methods):
            return entry[1]
    index = class_index(catalog)
    with _INDEX_LOCK:
        if len(_INDEXES) >= 6:
            _INDEXES.pop(next(iter(_INDEXES)))
        _INDEXES[id(methods)] = (methods, index)
    return index


def class_index(catalog):
    """The catalog's methods by the class name `method_class` looks them up with. Valid while the methods are not changed:
    compile_catalog uses one for its own pass and discards it."""
    root = Path(catalog['source_root'])
    index = _Index()
    index.length = len(catalog.get('methods', []))
    for item in catalog.get('methods', []):
        try:
            key = item.get('specialized_class') or item.get('qualified_class') or qualified_name(root, root / item["source_path"])
        except (DescriptorError, ValueError, KeyError):
            continue   # a method that cannot be named is never selectable by name
        index.setdefault(key, []).append(item)
    return index


@functools.lru_cache(maxsize=8192)
def _plain_name(text):
    """Is `text` a class name that split_type gives back unchanged, with no type arguments?"""
    from mtstudio.language.mt_types import split_type
    try:
        return split_type(text) == (text, [])
    except ValueError:
        return False


def method_class(catalog, class_name, type_parameters=(), index=None):
    if not type_parameters and type(class_name) is str and _plain_name(class_name):
        # The usual case, a plain class name found once in the index: what the full path below returns for it, without parsing the
        # name again and making a Path (a bicycle edit looks up 16,000 module classes; the catalog compile's pass, with its own index, 1,400).
        found = (catalog_index(catalog) if index is None else index).get(class_name)
        if found:
            matches = [item for item in found if item.get('selectable')]
            if len(matches) == 1 and not matches[0].get('type_parameters'):
                return matches[0]
    from mtstudio.language.mt_types import split_type, instantiate
    name, arguments = split_type(class_name)
    if arguments:
        from mtstudio.language.mt_port_types import ELEMENTS, port_type
        for arg in arguments:
            item,nested=split_type(arg)
            if not nested and item not in (ELEMENTS-{'Item','Result'}) | set(type_parameters) | {'Record','Boolean','String'}:
                raise DescriptorError('Unknown or unbound MT type argument '+item)
            port_type(arg,type_parameters)
    class_name = name + ('<' + ','.join(arguments) + '>' if arguments else '')
    root = Path(catalog['source_root'])
    if index is None:
        index = catalog_index(catalog)
    matches = [item for item in index.get(class_name, []) if item.get("selectable") or item.get('type_parameters') and (arguments or type_parameters)]
    if not matches and '.Variant_' in name and not arguments:
        from mtstudio.language.kg2_methods import parse_mt
        from mtstudio.studio.studio_configurations import apply_configuration
        base, encoded = name.rsplit('.Variant_', 1)
        try:
            variant = bytes.fromhex(encoded).decode('utf-8')
        except (UnicodeError, ValueError) as error:
            raise DescriptorError('Invalid component configuration name') from error
        original = method_class(catalog, base, index=index)
        path = root / original['source_path']
        if not original['source_path'].startswith('User Library/'):
            raise DescriptorError('Choose a configured component from the User Library')
        source = apply_configuration(root, path.read_text(encoding='utf-8-sig'), {'name': variant})[0]
        configured = next(m for m in parse_mt(path, root, source=source)['methods'] if m.get('selectable'))
        configured.update(id=original['id'] + '_variant_' + encoded, qualified_class=name)
        with _INDEX_LOCK:
            existing = next((m for m in catalog['methods'] if m.get('qualified_class') == name), None)
            if existing:
                return existing
            catalog['methods'].append(configured)
            index[name] = [configured]
        return configured
    if not matches and arguments:
        bases = [m for m in catalog['methods'] if m.get('qualified_class') == name and m.get('type_parameters')]
        if len(bases) == 1:
            bound = instantiate(bases[0], arguments, symbolic=type_parameters)
            catalog['methods'].append(bound)
            # the index must see what a scan would find next time
            index.setdefault(bound.get('specialized_class') or bound.get('qualified_class') or qualified_name(root, root / bound["source_path"]), []).append(bound)
            if isinstance(index, _Index) and index.length == len(catalog['methods']) - 1:
                index.length = len(catalog['methods'])
            return bound
    if not matches and catalog.get('problems'):
        for problem in catalog['problems']:
            relative, _, message = problem.partition(': ')
            try:
                found = qualified_name(root, root / relative) == name
            except ValueError:
                found = False   # the problem string did not start with a path under this root
            if found:
                raise DescriptorError(f'{class_name}: {message}' if message else problem)
    if len(matches) != 1:
        if matches:
            raise DescriptorError(f"Unavailable or ambiguous method class {class_name}: {len(matches)} files give a class of this name")
        if name in RETIRED: raise DescriptorError(f'{name} {RETIRED[name]}')
        from mtstudio.language.mt_instances import current_class
        if current_class(name) != name: raise DescriptorError(f'{name} was renamed on 2026-12-23: write {current_class(name)}')
        raise DescriptorError(f"Unavailable or ambiguous method class {class_name}{near_class(catalog, class_name)}")
    if matches[0].get('type_parameters') and not arguments and not type_parameters:
        raise DescriptorError(f'{class_name} requires explicit type arguments')
    return matches[0]


# Classes taken out of the library, with what to write instead: said when a file still calls one.
RETIRED = {'Collections.Maps.LegacyMap': 'was retired on 2026-12-21: write module Collections.Maps.Map<T, R> name; with name.items = ...; '
                                         'and name.method = bind(Class, {input: item, ...}) in the steps section',
           'Analysis.Structural.FEMAnalysis': 'was retired on 2026-12-22: use Simulation.Structural.StaticAnalysis, method "finite element"',
           'Optimization.DOE.DOEGenerator': 'was retired on 2026-12-22: use Optimization.DOE.SamplingPlan'}


def near_class(catalog, class_name) -> str:
    """' . Did you mean ...?' for a class that is not there: the same short name in another folder first, else the closest name."""
    import difflib
    names = sorted({m['qualified_class'] for m in catalog.get('methods', []) if m.get('qualified_class')})
    short = str(class_name).split('<')[0].rsplit('.', 1)[-1]
    near = [name for name in names if name.rsplit('.', 1)[-1] == short][:3] or difflib.get_close_matches(str(class_name), names, 1, 0.8)
    if not near:
        close = difflib.get_close_matches(short, sorted({name.rsplit('.', 1)[-1] for name in names}), 1, 0.8)
        near = [name for name in names if close and name.rsplit('.', 1)[-1] == close[0]][:3]
    return f". Did you mean {' or '.join(near)}?" if near else ''


def validate_public_access(descriptor, catalog):
    """A caller can only address declared exports of a reusable class."""
    from mtstudio.language.mt_method_ports import public_outputs
    contracts = {}
    for module in descriptor['methods']:
        definition = method_class(catalog, module['class'])
        signature = definition.get('method_signature')
        if not signature or not (definition.get('composite') or signature['output'].get('internal')):
            continue
        target = next(row['target'].removeprefix('geometryObjects.') for row in descriptor['realizations'] if row['method'] == module['id'])
        contracts[target] = signature
    def inspect(node, scope=None):
        if isinstance(node, list):
            for item in node: inspect(item, scope)
        elif isinstance(node, dict):
            if node.get('kind') == 'ref':
                path = reference(node).removeprefix('geometryObjects.')
                for target, signature in contracts.items():
                    if scope and scope.startswith(target + '.'):
                        continue
                    if path == target and signature['output'].get('internal'):
                        raise DescriptorError(f'{target}: connect an explicitly declared output port')
                    if path.startswith(target + '.'):
                        port = path[len(target) + 1:]
                        if port not in {row['name'] for row in [*public_outputs(signature), *signature.get('value_inputs', [])]}:
                            raise DescriptorError(f'{path}: not a declared public output port')
            for value in node.values(): inspect(value, scope)
    targets = {row['method']: row['target'].removeprefix('geometryObjects.') for row in descriptor['realizations']}
    for binding in descriptor['method_bindings']:
        alias = binding['target'].removeprefix('geometryMethods.').split('.')[0]
        inspect(binding['expression'], targets.get(alias))
    for binding in descriptor['bindings']:
        inspect(binding['expression'], binding['target'].removeprefix('geometryObjects.').rsplit('.', 1)[0])
    for row in descriptor['objects']:
        inspect(row['properties'], row['id'])


def expand_composites(descriptor, catalog):
    from mtstudio.language.mt_collection_components import specialize_calls
    descriptor = specialize_calls(copy.deepcopy(descriptor), catalog)
    validate_public_access(descriptor, catalog)
    result = copy.deepcopy(descriptor)
    expanded = set()
    groups = []
    while True:
        candidates = [module for module in result["methods"] if module["id"] not in expanded]
        if not candidates:
            break
        for module in candidates:
            expanded.add(module["id"])
            method = method_class(catalog, module["class"])
            body = method.get("composite")
            if not body:
                continue
            body = specialize_calls(copy.deepcopy(body), catalog)
            ancestors = module.get("composite_ancestors", [])
            if method["id"] in ancestors or len(ancestors) >= 8:
                raise DescriptorError("Cyclic or excessively nested composite method")
            signature = method["method_signature"]
            root = signature["output"]["name"]
            target = next(item["target"].removeprefix("geometryObjects.") for item in result["realizations"] if item["method"] == module["id"])
            host = next((item for item in result["objects"] if item["id"] == target), None)
            if host is None:
                raise DescriptorError(f"Composite target {target} is not declared")
            original = next((item for item in body["objects"] if item["id"] == root), None)
            if original is None or original["type"] not in OUTPUT_TYPE_COMPATIBILITY.get(signature["output"]["type"], [signature["output"]["type"]]):
                raise DescriptorError("Composite output must name a compatible declared geometry object")
            if host["type"] == "MethodOutput":
                host["type"] = original["type"]
            if module.get("label") is not None:
                host["properties"]["label"] = copy.deepcopy(module["label"])
            if original is None or original["type"] != host["type"]:
                raise DescriptorError("Composite output must name a matching declared geometry object")
            bindings = {item["target"].removeprefix("geometryMethods."): item["expression"] for item in result["method_bindings"]}
            parameters = {item["id"]: item for item in body["parameters"]}
            ports = {item["name"]: item for item in signature["value_inputs"]}
            borrowed = {}
            for spec in signature["geometry_inputs"]:
                expression = bindings.get(module['id'] + '.' + spec['name'])
                if expression is None or expression.get('kind') != 'ref':
                    raise DescriptorError(f"Missing composite geometry input {module['id']}.{spec['name']}")
                borrowed[spec['name']] = reference(expression).removeprefix('geometryObjects.')
            for port, spec in ports.items():
                parameter_name = (spec.get("source") or "").removeprefix("configuration.")
                parameter = parameters.get(parameter_name)
                key = module["id"] + "." + port
                if key not in bindings:
                    if not parameter:
                        raise DescriptorError(f"Missing composite input {key}")
                    result["method_bindings"].append({"target": key, "expression": copy.deepcopy(parameter["default"])})
            local_frames = [row["id"] for row in result["frames"] if row.get("source_kind", "frame") == "frame"]
            if not local_frames:
                result["frames"].append({"type": "CoordinateFrame", "id": "localFrame", "source_kind": "frame",
                                         "properties": {}})
                local_frames = ["localFrame"]
            if len(local_frames) != 1:
                raise DescriptorError("Composite caller must have one local frame")
            for frame in body["frames"]:
                properties = frame["properties"]
                if (literal(properties.get("parent")) not in (None, "none")
                    or literal(properties.get("translation"), [0, 0, 0]) != [0, 0, 0]
                    or literal(properties.get("rotation"), [0, 0, 0, 1]) != [0, 0, 0, 1]
                    or literal(properties.get("scale"), [1, 1, 1]) != [1, 1, 1]):
                    raise DescriptorError("Composite frame must be identity; use method inputs for positioning")
            symbols = {item["id"]: target if item["id"] == root else target + "." + item["id"]
                       for key in ("objects", "frames") for item in body[key]}
            symbols.update({frame["id"]: local_frames[0] for frame in body["frames"]})
            symbols.update(borrowed)
            method_ids = {item["id"]: module["id"] + "__" + item["id"] for item in body["methods"]}

            def qualify(value):
                if isinstance(value, list): return [qualify(item) for item in value]
                if not isinstance(value, dict): return value
                if value.get("kind") == "ref":
                    path = reference(value)
                    if path.startswith('inputs.'):
                        port = path.removeprefix('inputs.')
                        if port in borrowed:
                            return {'kind': 'ref', 'path': ['geometryObjects', *borrowed[port].split('.')]}
                        if port not in ports:
                            raise DescriptorError(f'Unknown composite input {port}')
                        return {'kind': 'method_value', 'method': module['id'], 'port': port, 'type': ports[port]['type']}
                    if path.startswith("configuration."):
                        parameter_name = path.removeprefix("configuration.")
                        port = next((key for key, spec in ports.items() if spec.get("source") == path), None)
                        if port is None:
                            raise DescriptorError(f"Composite parameters {parameter_name} is not a declared input")
                        return {"kind": "method_value", "method": module["id"], "port": port, "type": ports[port]["type"]}
                    path = path.removeprefix("geometryObjects.")
                    for symbol in sorted(symbols, key=len, reverse=True):
                        if path == symbol or path.startswith(symbol + "."):
                            if path == symbol and any(frame['id'] == symbol for frame in body['frames']):
                                return {'kind': 'ref', 'path': symbols[symbol].split('.')}
                            return {"kind": "ref", "path": ["geometryObjects", *symbols[symbol].split("."), *path[len(symbol):].strip(".").split(".")] if path != symbol else ["geometryObjects", *symbols[symbol].split(".")]}
                return {key: qualify(item) for key, item in value.items()}

            host["properties"] = {**qualify(copy.deepcopy(original["properties"])), **host["properties"]}
            for port, spec in ports.items():
                host["properties"].setdefault(port, {"kind": "method_value", "method": module["id"], "port": port, "type": spec["type"]})
            group = {"method": module["id"], "target": target, "members": [], "methods": [], "checks": [], "explicit_methods": [], 'frames': []}
            declared = {item["id"]: item for item in result["objects"]}
            authored_targets = {item["target"].removeprefix("geometryObjects.") for item in result["realizations"]}
            for item in body["objects"]:
                if item["id"] == root or item['id'] in borrowed: continue
                identifier = symbols[item["id"]]
                properties = qualify(copy.deepcopy(item["properties"]))
                for key in ("frame", "owner"):
                    if key not in properties and key in host["properties"]:
                        properties[key] = copy.deepcopy(host["properties"][key])
                if identifier in declared:
                    accepted = [item['type']]
                    if item['type'] == 'MethodOutput':
                        child = next(row for row in body['methods'] if row.get('target') == item['id'] or row.get('target') == 'geometryObjects.' + item['id'])
                        output = method_class(catalog, child['class'])['method_signature']['output']['type']
                        accepted = OUTPUT_TYPE_COMPATIBILITY.get(output, [output])
                    if declared[identifier]["type"] not in accepted:
                        raise DescriptorError(f"Composite child type mismatch at {identifier}")
                    declared[identifier]["properties"] = {**properties, **declared[identifier]["properties"]}
                else:
                    result["objects"].append({**item, "id": identifier, "properties": properties})
                group["members"].append(identifier)
            child_realizations = {item["method"]: item["target"].removeprefix("geometryObjects.") for item in body["realizations"]}
            for child in body["methods"]:
                child_target = symbols[child_realizations[child["id"]]]
                if child_target in authored_targets:
                    explicit_id = next(item["method"] for item in result["realizations"] if item["target"].removeprefix("geometryObjects.") == child_target)
                    group["methods"].append(explicit_id)
                    group["explicit_methods"].append(explicit_id)
                    next(item for item in result["methods"] if item["id"] == explicit_id)["composite_parent"] = module["id"]
                    continue
                row = copy.deepcopy(child)
                row.update(id=method_ids[child["id"]], target="geometryObjects." + child_target,
                           composite_parent=module["id"], composite_ancestors=[*ancestors, method["id"]])
                result["methods"].append(row)
                result["realizations"].append({"target": row["target"], "method": row["id"]})
                group["methods"].append(row["id"])
            for binding in body["method_bindings"]:
                alias, port = binding["target"].split(".", 1)
                if method_ids[alias] not in group["methods"]: continue
                result["method_bindings"].append({"target": method_ids[alias] + "." + port, "expression": qualify(binding["expression"])})
            existing_bindings = {item["target"] for item in result["bindings"]}
            for binding in body["bindings"]:
                target_ref = qualify({"kind": "ref", "path": binding["target"].split(".")})
                qualified_target = reference(target_ref)
                if qualified_target not in existing_bindings:
                    result["bindings"].append({"target": qualified_target, "expression": qualify(binding["expression"])})
            for parameter_name, parameter in parameters.items():
                if parameter.get("domain"):
                    port = next((key for key, spec in ports.items() if spec.get("source") == "configuration." + parameter_name), None)
                    if port:
                        group["checks"].append({"kind": "range", "expression": qualify({"kind": "ref", "path": ["configuration", parameter_name]}), "bounds": parameter["domain"]})
            group["checks"].extend(qualify(copy.deepcopy(body.get("constraints", []))))
            from mtstudio.language.mt_method_ports import public_outputs
            public = public_outputs(signature)
            from mtstudio.language.mt_port_types import is_value_type
            def source_symbol(port):
                source = port.get('source', port['name'])
                if source in symbols: return symbols[source]
                alias, _, output_name = source.rpartition('.')
                child = next((item for item in body['methods'] if child_realizations[item['id']] == alias), None)
                if child:
                    contract = method_class(catalog, child['class'])['method_signature']
                    output = next((item for item in public_outputs(contract) if item['name'] == output_name), None)
                    if not output or output['type'] != port['type'] or contract['output'].get('internal'):
                        raise DescriptorError(f'{source}: composite output must name a compatible public geometry output')
                    return symbols[alias]
                return target + '.' + source
            group['exposed_ports'] = {port['name']: source_symbol(port)
                                      for port in public if not is_value_type(port['type']) and (port.get('source') or signature['output'].get('internal'))}
            for public_name, source in group['exposed_ports'].items():
                if source==target:continue  # An explicit primary source is the host, not a profile-of-self relationship.
                host['properties'].setdefault(public_name, {'kind': 'ref', 'path': ['geometryObjects', *source.split('.')]})
            group['output_values'] = {port['name']: qualify({'kind': 'ref', 'path':
                ['configuration' if port.get('source_namespace') == 'configuration' else 'geometryObjects', *port['source'].split('.')]})
                for port in public if is_value_type(port['type'])}
            groups.append(group)
            if len(result["objects"]) > 2000 or len(result["methods"]) > 2000:
                raise DescriptorError("Composite expansion exceeds the 2000-object/method limit")
    result["composites"] = groups
    return result
