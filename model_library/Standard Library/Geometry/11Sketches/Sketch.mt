MT Sketch {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A constrained 2D sketch on a plane: points, lines, arcs (counter-clockwise unless cw), circles, ellipses and splines, rectangle, slot and polygon shorthands, fillets, construction edges and the built-in H and V axes, with horizontal, vertical, tangent, equal, symmetric and dimension constraints (dim angle L M D: from L to M counter-clockwise; dim corner L M D: the angle inside the corner). Lengths are metres or carry mm, cm, m, in or ft (47.5mm). Outputs the exact closed profile (several separate outlines are separate regions) for Extrude and Revolve, and its centre line as an axis. Open chains of lines, arcs and splines (loose ends) are paths, not profile: paths lists each one (for sweeps, patterns along a path and weldment members) and path is the first, or the outer outline of a closed sketch; an extrude of a sketch with no closed loop says which ends are loose. lines lists every drawn line (not construction lines), open or closed, in the order written: give it to StructuralMember paths for a weldment skeleton, one member per line. Entries of dimensions, written #0, #1 ..., can follow model parameters, and so can entries of angles, written @0, @1 .... Statement reference: docs/architecture/MT_SKETCH_LANGUAGE.md."; useWhen "Use it to draw a constrained 2D profile on a plane; for a path through space use Sketch3D."; }
  methodSignature {
    values configuration;
    output ClosedProfile profile;
    output Curve path;
    output List<Curve> paths;
    output List<Curve> included;
    output Line axis;
    output Plane plane;
    output List<Line> lines;
  }
  configuration {
    parameter Plane plane required;
    parameter List<Solid> references default [];
    parameter List<String> entities required;
    parameter List<Length> dimensions default [];
    parameter List<Angle> angles default [];
  }
  algorithm {
    operation createSketch;
  }
}
