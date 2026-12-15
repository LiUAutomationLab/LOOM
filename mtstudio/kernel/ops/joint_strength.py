"""Strength of a joint by hand formulas (2026-12-14): a weld, bolts, rivets, a bond layer or clinch points of the model, and the load the user types.
The joint goes through unchanged. Loads are in kN and strengths in MPa, as plain numbers (SteppedShaft takes its moment in Nm the same way)."""


def _call(function):
    def run(raw):
        from mtstudio.kernel import geometry_strength
        return getattr(geometry_strength, function)(raw)
    return run


def _op(inputs, function, words):
    inputs = {'joint': 'List<Solid>', 'shear': 'Real', 'tension': 'Real', **inputs}
    return inputs, {'joint': 'List<Solid>', 'utilisation': 'Real', 'passes': 'Boolean'}, {key: 'inputs.' + key for key in inputs}, _call(function), words


R, L, I, STR, B = 'Real', 'Length', 'Integer', 'String', 'Boolean'
PLATE = {'plateThickness': L, 'plateMaterial': STR, 'plateStrength': R, 'edgeDistance': L, 'sideDistance': L, 'pitch': L, 'partialFactor': R}
KERNEL_OPS = {
    'weldStrength': _op({'strength': R, 'correlation': R, 'partialFactor': R, 'leg': L, 'length': L}, 'op_weld_strength', 'The throat stress of fillet welds under a load'),
    'boltStrength': _op({'grade': STR, 'shearPlanes': I, 'threadInShear': B, **PLATE, 'hole': L, 'size': STR, 'count': I}, 'op_bolt_strength', 'Bolts in shear and tension, and the plate they bear on'),
    'rivetStrength': _op({'strength': R, 'shearEach': R, 'tensionEach': R, 'shearPlanes': I, **PLATE, 'count': I}, 'op_rivet_strength', 'Rivets in shear and tension, and the sheet they bear on'),
    'bondStrength': _op({'shearStrength': R, 'tensionStrength': R, 'safetyFactor': R, 'area': R}, 'op_bond_strength', 'The mean stress in a glued, soldered or brazed joint'),
    'pointStrength': _op({'shearEach': R, 'tensionEach': R, 'safetyFactor': R, 'count': I}, 'op_point_strength', 'Clinch points or spot welds against the force one held in a test'),
}
