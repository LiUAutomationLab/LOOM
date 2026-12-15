"""A colour on every operation that takes a material (docs/implementation-notes/APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, gap 10).

Painting a welded frame used to need a BodyAppearance per weld bead, and a bent tube, a frame member or a fastener could not be given a
colour where it was made. Each of these operations now takes `colour` (#rrggbb, a colour name or a material name, as AssignMaterial's):
empty, the default, leaves the result exactly as it was; set, every solid the operation gives is drawn in that colour. The material, and
so the density and mass, stay.
"""

COLOURED = ('frameMember', 'gusset', 'gussetAtFaces', 'weldBead', 'weldBeadAtFaces', 'intermittentWeldAtFaces', 'weldAtContact',
            'fastenerPart', 'customFrameMember', 'bentTube', 'threadedRod', 'cableTravel', 'pipeRun', 'cableRun', 'pipePiece', 'pipeTee',
            'splineCable', 'pipeBranch', 'pipeFlange', 'pipeCap', 'pipeReducer', 'standardPart',
            'ladder', 'handrail', 'stairFlight', 'bondLayer')


def _painted(value, colour):
    if isinstance(value, dict):
        return {**value, 'color': colour}
    if isinstance(value, (list, tuple)):
        return [_painted(item, colour) for item in value]
    return value


def _colour_wrap(name):
    def wrap(impl):
        def run(raw):
            result = impl(raw)
            text = str(raw.get('colour') or '').strip()
            if not text:
                return result
            from mtstudio.kernel.geometry_appearance_options import _colour
            from mtstudio.kernel.geometry_kernel import KERNEL
            colour = _colour(text)
            outputs = KERNEL[name][1]
            if set(outputs) == {'solid'}:
                return _painted(result, colour)
            if not isinstance(result, dict):
                return result
            return {key: _painted(value, colour) if outputs.get(key) in ('Solid', 'List<Solid>') and key != 'header' else value for key, value in result.items()}
        return run
    return wrap


EXTENDS = {name: ({'colour': 'String'}, _colour_wrap(name)) for name in COLOURED}
