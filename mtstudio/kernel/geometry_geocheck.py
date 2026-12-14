"""Check geometry: is each solid sound enough to trust (to export, to cut, to mill)?

One row per solid and test, as CSV: solid, test, status (ok, warn, fail), detail. The tests: Open CASCADE's own validity check (BRepCheck), its boolean argument analyzer
(self-intersections, small edges, bad faces, which are what make later booleans fail), free edges (a solid should have none), and very small edges."""
from __future__ import annotations

import csv
import io


def _count_edges(shape):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    count, explorer = 0, TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def _free_edges(shape):
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    bounds = ShapeAnalysis_FreeBounds(shape, 1e-6, False, False)
    return _count_edges(bounds.GetClosedWires()) + _count_edges(bounds.GetOpenWires())


def _small_edges(shape, longest):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    limit = max(longest * 1e-5, 1e-7)
    small, explorer = 0, TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        if GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(occ_edge(explorer.Current()))) < limit:
            small += 1
        explorer.Next()
    return small, limit


def _analyzer_faulty(shape):
    from OCP.BOPAlgo import BOPAlgo_ArgumentAnalyzer
    analyzer = BOPAlgo_ArgumentAnalyzer()
    analyzer.SetShape1(shape)
    analyzer.SelfInterMode = True
    analyzer.SmallEdgeMode = True
    analyzer.RebuildFaceMode = True
    analyzer.Perform()
    return analyzer.HasFaulty()


def check_rows(name, shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mtstudio.kernel.occ_compat import bbox_limits
    rows = []
    valid = BRepCheck_Analyzer(shape).IsValid()
    rows.append((name, 'Valid shape', 'ok' if valid else 'fail',
                 'Open CASCADE finds no fault in the shape' if valid else 'Open CASCADE reports the shape as invalid (a bad face, edge or orientation); repair or rebuild it'))
    try:
        faulty = _analyzer_faulty(shape)
        rows.append((name, 'Boolean readiness', 'fail' if faulty else 'ok',
                     'self-intersection, tiny edges or a face that cannot be rebuilt: booleans on this solid may fail' if faulty else 'no fault found that would stop a boolean'))
    except Exception as exc:   # the analyzer is a diagnostic: its own failure is a note, not a verdict on the model
        rows.append((name, 'Boolean readiness', 'warn', f'could not be run ({exc})'))
    free = _free_edges(shape)
    rows.append((name, 'Closed shell', 'fail' if free else 'ok', f'{free} free edges: the skin has holes' if free else 'no free edges'))
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    limits = bbox_limits(box)
    longest = max(limits[3] - limits[0], limits[4] - limits[1], limits[5] - limits[2])
    small, limit = _small_edges(shape, longest)
    rows.append((name, 'Tiny edges', 'warn' if small else 'ok',
                 f'{small} edges shorter than {limit * 1000:.4g} mm' if small else 'no edge is tiny against the size of the solid'))
    return rows


def geometry_check(shapes):
    """CSV for [(name, shape)]."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['solid', 'test', 'status', 'detail'])
    for name, shape in shapes:
        for row in check_rows(name, shape):
            writer.writerow(row)
    return out.getvalue().encode('utf-8')
