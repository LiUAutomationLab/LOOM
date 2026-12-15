"""A run of unions (or of cuts) made in one Open CASCADE operation.

A model written one feature at a time asks for `((a + b) + c) + d`: each step is a Boolean of the whole growing solid with one more tool, and
each one is then merged (UnifySameDomain) and checked for validity. The wing-beam stringer rebuilt from STEP is ten unions and three cuts of
solids with hundreds of faces: 107 s done one after the other, 22 s done as one fuse of the first solid with all ten tools and one cut with the
three tools (volumes agree to 0.001 mm3). Open CASCADE's general fuse takes any number of arguments and tools; the intermediate solids were
never wanted, only the last.

`one_shot(spec)` answers for a Boolean spec that ends a run of two or more steps of the same kind, or declines (None) and leaves the step-by-step
build to do it: when the result is not one valid solid, when a tool seems lost (the volume says it changed nothing), or when anything raises.
Declining costs a failed attempt, never a different answer. The spec is not changed, so the cache keys, the specs other code reads (drawing
features, feature copy) and the models saved on disk stay as they were."""

MIN_STEPS = 2    # a run shorter than this is one ordinary Boolean
LOST = 1e-6      # share of the volume: a union that did not grow, or a cut that took nothing away (see geometry_kernel.LOST_TOOL), is looked at again by the step-by-step build


def run_of(spec):
    """(kind, base spec, [tool specs, first applied first]) for a Boolean spec ending a run of at least MIN_STEPS steps of the same kind, else None.
    A run is what a `tools` list makes: each inner step is marked partial and is the target of the next."""
    kind = spec.get('kind')
    if spec.get('op') != 'boolean' or kind not in ('union', 'difference'):
        return None
    tools, node = [], spec
    while isinstance(node, dict) and node.get('op') == 'boolean' and node.get('kind') == kind and (node is spec or node.get('partial')):
        tools.append(node['b'])     # only the steps a `tools` list made (marked partial): a model written one step at a time builds each of its steps, so
        node = node['a']            # folding those into one operation would redo the whole run at every step
    if len(tools) < MIN_STEPS:
        return None
    return kind, node, tools[::-1]


def one_shot(spec):
    """The single solid a run of unions or of cuts makes when done in one operation, or None to have the steps built one after the other."""
    found = run_of(spec)
    if found is None:
        return None
    kind, base_spec, tool_specs = found
    from mtstudio.kernel import geometry_kernel as kernel
    try:
        base = kernel.build_shape(base_spec)
        tools = [kernel.build_shape(tool) for tool in tool_specs]
        shape = _fuse_or_cut(kind, base, tools)
        if shape is None or shape.IsNull() or kernel._solid_count(shape) != 1:
            return None
        from mtstudio.kernel.geometry_mesh import is_valid
        if not is_valid(shape):
            return None
        before, after = kernel._volume(base), kernel._volume(shape)
        if before <= 0:
            return None
        volumes = [kernel._volume(tool) for tool in tools]
        if kind == 'union':
            if after < max([before, *volumes]) * (1 - LOST) or after <= max([before, *volumes]) * (1 + LOST):
                return None      # the result is no bigger than its biggest part: a tool may have been dropped
        elif not after < before * (1 - LOST):
            return None          # a cut that took nothing away
        return kernel._single_solid(shape, f'Boolean {kind}')
    except Exception:
        return None


def _fuse_or_cut(kind, base, tools):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel import geometry_kernel as kernel, history_naming
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import list_of_shape
    builder = {'union': BRepAlgoAPI_Fuse, 'difference': BRepAlgoAPI_Cut}[kind]()
    arguments, parts = list_of_shape(), list_of_shape()
    arguments.Append(base)
    for tool in tools:
        parts.Append(tool)
    builder.SetArguments(arguments)
    builder.SetTools(parts)
    tune(builder)
    builder.Build()
    if not builder.IsDone():
        return None
    shape = builder.Shape()
    history_naming.record(kind, builder, [('A', base), *[(f'T{index}', tool) for index, tool in enumerate(tools)]], shape)
    if kind == 'union':
        from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
        from mtstudio.kernel.geometry_mesh import is_valid
        unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
        unify.Build()
        merged = unify.Shape()
        history_naming.record('merge', history_naming.History(unify.History()), [('M', shape)], merged)
        if is_valid(merged) or not is_valid(shape):     # merging faces is cosmetic: never let it turn a good union into a bad one (see _boolean_shape)
            shape = merged
    return shape
