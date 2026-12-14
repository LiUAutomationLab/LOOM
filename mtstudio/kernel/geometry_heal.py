"""Repair a solid that Open CASCADE considers invalid, or that came from another program with tiny faces and loose tolerances.

The steps are the usual ones, in order: `ShapeFix_Shape` (closes small gaps, fixes wire order and orientation, widens tolerances where edges and faces
barely miss), `SameParameter` so an edge's curves agree, `ShapeUpgrade_UnifySameDomain` (merges faces that lie on one surface, which also removes sliver
faces left by a cut), and a check of the result. A solid that is already valid passes through unchanged. The result is never worse: if repair makes a
valid solid invalid it is not used.
"""
from __future__ import annotations
from mtstudio.kernel import kernel_options


def is_valid(shape) -> bool:
    from OCP.BRepCheck import BRepCheck_Analyzer
    return BRepCheck_Analyzer(shape).IsValid()


def max_tolerance(shape) -> float:
    from OCP.ShapeAnalysis import ShapeAnalysis_ShapeTolerance
    return ShapeAnalysis_ShapeTolerance().Tolerance(shape, 1)


def small_faces(shape, size: float = 1e-4) -> int:
    """How many faces have an area below size squared (metres): slivers that a cut or an import left behind."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    count, explorer = 0, TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(explorer.Current(), props)
        if props.Mass() < size * size:
            count += 1
        explorer.Next()
    return count


def heal_shape(shape, tolerance: float | None = None):
    """The repaired shape and a report: {'valid_before', 'valid_after', 'tolerance_before', 'tolerance_after', 'small_faces_before', 'small_faces_after', 'changed'}."""
    from OCP.ShapeFix import ShapeFix_Shape
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    report = {'valid_before': is_valid(shape), 'tolerance_before': max_tolerance(shape), 'small_faces_before': small_faces(shape)}
    if report['valid_before'] and not report['small_faces_before']:     # nothing to repair: the solid passes through as it is
        report.update(valid_after=True, tolerance_after=report['tolerance_before'], small_faces_after=0, changed=False)
        return shape, report
    from mtstudio.kernel.kernel_options import HEAL
    fixer = ShapeFix_Shape(shape)
    fixer.SetPrecision(HEAL if tolerance is None else tolerance)
    fixer.Perform()
    healed = fixer.Shape()
    try:
        unify = ShapeUpgrade_UnifySameDomain(healed, True, True, True)
        unify.Build()
        merged = unify.Shape()
        if is_valid(merged) or not is_valid(healed):
            healed = merged
    except Exception:     # merging faces is a tidy-up: the fixed shape stands if it cannot be done
        pass
    if report['valid_before'] and not is_valid(healed):
        healed = shape      # repair must never make a good solid bad
    report.update(valid_after=is_valid(healed), tolerance_after=max_tolerance(healed), small_faces_after=small_faces(healed))
    report['changed'] = healed is not shape
    return healed, report


def op_repair(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
    tolerance = _num(raw.get('tolerance', 1e-6), 'tolerance', positive=True) if raw.get('tolerance') is not None else kernel_options.HEAL
    result = native_solid({'op': 'repair', 'solid': spec_of(raw['solid']), 'tolerance': tolerance})
    for key in ('material', 'color', 'density', 'opacity', 'properties'):
        if key in raw['solid']:
            result[key] = raw['solid'][key]
    return result


def make_repair(s):
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    healed, report = heal_shape(build_shape(s['solid']), s.get('tolerance'))
    if not report['valid_after']:
        raise ValueError('Repair could not make this solid valid: its faces do not close into a solid. Rebuild the faulty feature, or try a larger tolerance')
    return _single_solid(healed, 'Repair')
