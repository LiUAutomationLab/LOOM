MT ReferenceSketch {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A constrained sketch that also reads solids (the references list, written 0, 1 ...): the statements project NAME I (the outline of solid I seen square onto the sketch plane), silhouette NAME I (hidden edges too), intersect NAME I (where the plane cuts it), include NAME I (all its edges flattened onto the plane), face NAME I (its edges that lie in the sketch plane: the outline of the face the sketch is on, exact and following the solid, as Convert Entities) and spun NAME I AXIS (the outline it sweeps spinning about the sketch line AXIS) bring that geometry in as fixed construction to dimension and constrain against, or as profile edges with profile written last. They are worked out again whenever the solids change. Every other statement is a Sketch statement (docs/architecture/MT_SKETCH_LANGUAGE.md); entities gives the statements as written out."; useWhen "Use it to draw a 2D sketch that projects the outline of existing solids onto the plane."; }
  outputs {
    output ClosedProfile profile;
    output Curve path;
    output List<Curve> paths;
    output List<Curve> included;
    output Line axis;
    output Plane plane;
    output List<String> entities;
    output List<Line> lines;
    output List<Point> points;
  }
  parameters {
    parameter Plane plane required;
    parameter List<String> entities required;
    parameter List<Length> dimensions default [];
    parameter List<Angle> angles default [];
    parameter List<Integer> counts default [];
    parameter List<Size> sizes default [];
    parameter List<Solid> references default [];
    parameter List<Plane> sketches default [];
    parameter List<Curve> curves default [];
    parameter List<Line> axes default [];
    parameter List<Point> marks default [];
  }
  steps {
    operation referenceSketch;
  }
}
