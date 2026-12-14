"""Placement bindings on a module (audit AS-014, 2026-12-09; docs/proposals/COMPONENT_ONE_STATEMENT.md).

Any module whose class has a Solid or List<Solid> output may be given four optional bindings that no class declares:

    module Kitchen.Cup cup;
    cup.placeDx = 100 mm; cup.placeDy = 0 mm; cup.placeDz = 5 mm; cup.placeAngle = 90 deg;

An absent binding is 0. After the module runs, each of its Solid / List<Solid> outputs is moved rigidly exactly as PlaceSolid moves it
(the same class is called, so the geometry, the carried call chain and the picks are the same as with the two-module form
`module Geometry.Operations.PlaceSolid cup_place_solid; cup_place_solid.solid = cup.solid; ...`): turned by placeAngle about the
vertical (world Z) axis through the origin, then shifted by (placeDx, placeDy, placeDz). Every reader of the module (`cup.solid`)
sees the moved solid.

The move is its own call (path `<module path>.place_<port>`, declared at the module's line), so the call cache and the project's held
results key it by the place values: the part itself is built once whatever its place, and a new place moves it again.
"""
from __future__ import annotations

PORTS = {'placeDx': 'Length', 'placeDy': 'Length', 'placeDz': 'Length', 'placeAngle': 'Angle'}
ORDER = ('placeDx', 'placeDy', 'placeDz', 'placeAngle')
TO_PLACE_SOLID = {'placeDx': 'dx', 'placeDy': 'dy', 'placeDz': 'dz', 'placeAngle': 'angle'}
FROM_PLACE_SOLID = {value: key for key, value in TO_PLACE_SOLID.items()}
PLACE_CLASS = 'Geometry.Operations.PlaceSolid'
SOLID_TYPES = ('Solid', 'List<Solid>')


def is_place_port(port) -> bool:
    return port in PORTS


def solid_outputs(signature: dict | None) -> list[dict]:
    """The outputs of a class that a place moves: its Solid and List<Solid> outputs (the authored ones; a sub-assembly's generated
    `parts` port is made from them after the move)."""
    return [row for row in (signature or {}).get('outputs', []) if row.get('type') in SOLID_TYPES]


def placeable(signature: dict | None) -> bool:
    return bool(solid_outputs(signature))


def refusal(module: str, class_name: str, port: str) -> str:
    short = str(class_name).rsplit('.', 1)[-1]
    return (f"{module}.{port}: {port} places a part's solids, and {short} has no Solid or List<Solid> output, so there is nothing to "
            f"place. Remove the line (placeDx, placeDy, placeDz and placeAngle are only for modules that make solids).")


def split(bindings: dict, signature: dict | None = None) -> tuple[dict, dict]:
    """(the class's own bindings, the place bindings). A port the class declares itself stays its own."""
    declared = {row['name'] for key in ('value_inputs', 'geometry_inputs') for row in (signature or {}).get(key, [])}
    own, place = {}, {}
    for key, value in (bindings or {}).items():
        (place if key in PORTS and key not in declared else own)[key] = value
    return own, place


def check(module: str, class_name: str, signature: dict | None, ports) -> None:
    """Refuse a place binding on a module whose class makes no solid (raises DescriptorError)."""
    wanted = [port for port in ports if port in PORTS]
    if wanted and not placeable(signature):
        from mtstudio.language.mt_descriptor import DescriptorError
        raise DescriptorError(refusal(module, class_name, wanted[0]))


def move(runtime, results: dict, place: dict, signature: dict, child_path: str, stack: tuple, declared_at: dict | None) -> dict:
    """The module's results with its Solid / List<Solid> outputs moved by the place values ({port: Datum Length/Angle}).
    A place of all zeros moves nothing. Returns a new dict; the given results (perhaps shared with the call cache) are not changed."""
    from mtstudio.language.mt_compute import Datum
    numbers = {TO_PLACE_SOLID[key]: value for key, value in place.items()}
    if not any(float(getattr(value, 'value', 0) or 0) for value in numbers.values()):
        return results
    from mtstudio.language.mt_composites import method_class
    placer = method_class(runtime.catalog, PLACE_CLASS)
    arguments = {key: numbers.get(key, Datum('Angle' if key == 'angle' else 'Length', 0.0)) for key in ('angle', 'dx', 'dy', 'dz')}
    moved = dict(results)
    for port in solid_outputs(signature):
        value = results.get(port['name'])
        if value is None:
            continue
        base = f"{child_path}.place_{port['name']}"
        if port['type'] == 'Solid':
            moved[port['name']] = runtime.call(placer, {'solid': value, **arguments}, base, stack, declared_at)['solid']
        else:
            moved[port['name']] = Datum(value.type, [runtime.call(placer, {'solid': item, **arguments}, f'{base}[{index}]', stack, declared_at)['solid']
                                                     for index, item in enumerate(value.value)])
    return moved


def texts(bindings: dict) -> dict:
    """The place bindings of a module as written, by PlaceSolid's names ({dx, dy, dz, angle: text}); {} when it has none."""
    return {TO_PLACE_SOLID[key]: str(value).strip() for key, value in (bindings or {}).items() if key in PORTS}
