"""RemoveSmallSolids: drop the crumbs a cut or an import leaves in a multi-body part (work package P5, row A6).

ShapeFix_FixSmallSolid judged by volume: every solid smaller than minimumSize cubed is removed; the rest stay as they are (one solid comes out as
a solid, several as a multi-body part). Nothing else about the shape changes, so a part with no crumbs passes through unchanged.
"""


def op_remove_small_solids(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
    size = _num(raw.get('minimumSize', 0.001), 'minimumSize', positive=True)
    result = native_solid({'op': 'remove_small_solids', 'solid': spec_of(raw['solid']), 'minimum_volume': size ** 3})
    for key in ('material', 'color', 'density', 'opacity', 'properties'):
        if key in raw['solid']:
            result[key] = raw['solid'][key]
    return result


def make_remove_small_solids(spec):
    from mtstudio.kernel.geometry_body_checks import remove_small_solids, small_solids
    from mtstudio.kernel.geometry_kernel import build_shape
    shape = build_shape(spec['solid'])
    cleaned, _ = remove_small_solids(shape, spec['minimum_volume'])
    if small_solids(cleaned, 0.0)[1] == 0:
        raise ValueError('RemoveSmallSolids would remove every solid: make minimumSize smaller')
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_solid
    solids, explorer = [], TopExp_Explorer(cleaned, TopAbs_SOLID)
    while explorer.More():
        solids.append(occ_solid(explorer.Current()))
        explorer.Next()
    if len(solids) == 1:
        return solids[0]
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for solid in solids:
        builder.Add(compound, solid)
    return compound


KERNEL_OPS = {
    'removeSmallSolids': ({'solid': 'Solid', 'minimumSize': 'Length'}, {'solid': 'Solid'},
                          {'solid': 'inputs.solid', 'minimumSize': 'inputs.minimumSize'},
                          op_remove_small_solids,
                          'Open CASCADE ShapeFix_FixSmallSolid: removes the solids of a part smaller than minimumSize cubed (crumbs left by a cut or an import)'),
}

BUILDERS = {'remove_small_solids': make_remove_small_solids}
