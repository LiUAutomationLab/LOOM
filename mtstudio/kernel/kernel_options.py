"""One place for the speed switches of the Open CASCADE calls. Set MT_KERNEL_SERIAL=1 to turn them all off (to compare speed, or to rule them out when a model misbehaves)."""
import os

SERIAL = os.environ.get('MT_KERNEL_SERIAL', '') not in ('', '0')
MESH_PARALLEL = not SERIAL        # BRepMesh_IncrementalMesh isInParallel
BOOLEAN_PARALLEL = not SERIAL     # BOPAlgo_Options.SetRunParallel
BOOLEAN_OBB = False               # SetUseOBB stays off (2026-12-14): on shapes that carry display triangles the oriented boxes left out pairs that touch, and a pin standing 3 mm in a block shared nothing with it. No slower on RoadBike, ToolBox or Bicycle
HISTORY_NAMING = os.environ.get('MT_HISTORY_NAMING', '1') not in ('', '0')   # booleans and fillets name their faces from OCC history (history_naming)


# ---- tolerances: one place for the fuzzy value and the sewing / repair tolerances (metres) the kernel calls use
FUZZY = 0.0                 # booleans: exact by default (BOPAlgo_Options.SetFuzzyValue 0); a caller that needs a fuzzy boolean passes its own
FUZZY_GAP = 2e-5            # a union of two solids this close (rounded coordinates leave gaps like this) is retried with this fuzzy value
SEWING = 1e-6               # BRepBuilderAPI_Sewing of faces Open CASCADE built (face replace, evolved sweep, sewn surfaces)
SEWING_FINE = 1e-7          # the four helical faces of a modelled thread: a finer tolerance so a fine pitch is not closed up
HEAL = 1e-6                 # ShapeFix_Shape precision of Repair and of the automatic repair after an import or a failed check
HEAL_STEPS = (1e-6, 1e-5, 5e-5)   # an imported solid that a tight repair cannot fix is tried looser, in this order


def tune(operation, glue=None, fuzzy=None):
    """Apply the boolean speed options to an algorithm object (BRepAlgoAPI_* or BOPAlgo_*) before Build(); returns it. `fuzzy` (metres)
    overrides FUZZY for this one operation."""
    from mtstudio.kernel.native_workers import stage
    stage(type(operation).__name__.removeprefix('BRepAlgoAPI_'))
    operation.SetRunParallel(BOOLEAN_PARALLEL)
    operation.SetNonDestructive(True)      # shapes are shared between operations and models: a Boolean that raised the tolerance of an argument changed what the next one saw
    operation.SetUseOBB(BOOLEAN_OBB)
    if glue is not None:
        operation.SetGlue(glue)
    value = FUZZY if fuzzy is None else fuzzy
    if value:
        operation.SetFuzzyValue(value)
    return operation


def sewing(tolerance=None):
    """A BRepBuilderAPI_Sewing with SEWING (or the given tolerance)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    return BRepBuilderAPI_Sewing(SEWING if tolerance is None else tolerance)


# ---- mesh quality: one place for how a solid is turned into triangles
# `deflection` is the largest distance (metres) between a triangle and the true surface, `angular` the largest turn (radians) between neighbouring triangles.
PREVIEW = (0.015, 0.15)       # the quick preview of a solid or face (a bigger part gets a larger deflection, see geometry_kernel.QUALITY_FACTORS)
EXPORT = (0.0005, 0.2)        # files written for other programs: fine on curves, a little looser on the angle


def triangulate(shape, deflection, angular, *, interior=None, min_size=None, surface_check=True):
    """Triangulate `shape` in place (BRepMesh_IncrementalMesh through IMeshTools_Parameters, which the six call sites used to spell out by hand with
    five positional numbers). `min_size` stops the mesher cutting triangles smaller than that many metres, for parts with many tiny faces.
    `interior` is the angle allowed inside a face; without it Open CASCADE takes twice `angular`, the one for the edges.
    `surface_check=False` turns off Open CASCADE's check of each triangle's middle against the surface (ControlSurfaceDeflection): the edges are
    still cut to the deflection, but a face is not refined inside them. Used for small bodies (geometry_kernel.SMALL_BODY): a lofted weld bead
    of 8 mm (362 ruled B-spline faces, nearly flat) went from 75,820 triangles to 722 with no difference at any zoom that shows the frame."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.IMeshTools import IMeshTools_Parameters
    from mtstudio.kernel.native_workers import stage
    stage('Meshing faces')
    parameters = IMeshTools_Parameters()
    parameters.Deflection = deflection
    parameters.Angle = angular
    if interior:
        parameters.AngleInterior = interior
    parameters.Relative = False
    parameters.InParallel = MESH_PARALLEL
    if min_size:
        parameters.MinSize = min_size
    if not surface_check:
        parameters.ControlSurfaceDeflection = False
    BRepMesh_IncrementalMesh(shape, parameters).Perform()


class _Built:
    """A boolean already built with the speed options: answers like the BRepAlgoAPI object, and a later Build() call does not run it again."""
    def __init__(self, operation):
        self._operation = operation

    def Build(self, *args):
        return None

    def __getattr__(self, name):
        return getattr(self._operation, name)


def tuned_boolean(kind, argument, tool, glue=None):
    """BRepAlgoAPI_Cut / Fuse / Common of two shapes with the speed options (parallel): the same result as kind(argument, tool),
    about 30% faster on heavy shapes (modelled threads in a plate: 0.71 s -> 0.50 s), no slower on small ones."""
    from mtstudio.kernel.occ_compat import list_of_shape
    operation = kind()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(argument)
    tools.Append(tool)
    operation.SetArguments(arguments)
    operation.SetTools(tools)
    tune(operation, glue)
    operation.Build()
    if operation.IsDone():
        from mtstudio.kernel import history_naming
        history_naming.record(kind.__name__.replace('BRepAlgoAPI_', '').lower(), operation, [('A', argument), ('T', tool)])
    return _Built(operation)


def moved_shape(shape, trsf):
    """`shape` placed by `trsf`: a rigid move (no scale, no mirror) shares the geometry through a location (TopLoc_Location), in constant time;
    any other transformation is copied as BRepBuilderAPI_Transform(shape, trsf, True) does."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.TopLoc import TopLoc_Location
    if abs(trsf.ScaleFactor() - 1.0) < 1e-12 and not trsf.IsNegative():
        return shape.Moved(TopLoc_Location(trsf))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()
