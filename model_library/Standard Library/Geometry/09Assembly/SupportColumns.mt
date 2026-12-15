MT SupportColumns {
  descriptor { usage Template; }
  about { summary "MT-authored vertical support axes and native flat-capped circular column solids ending at a common ground elevation. No structural capacity or fused connection is claimed."; useWhen "Use it to create vertical cylindrical columns from a list of points, all ending at a common ground elevation."; }
  outputs {
    output List<Line> axes source steps.axes.lines;
    output List<Solid> solids source steps.members.solids;
  }
  parameters {
    parameter List<Point> nodes required;
    parameter Length groundZ default 0 m;
    parameter Length radius domain [0.000001 m,10 m] default 0.18 m;
  }
  steps {
    module Geometry.Curves.VerticalLinesToElevation axes;
    module Geometry.Solids.CylindersAlongLines members;
    axes.nodes = inputs.nodes; axes.groundZ = inputs.groundZ;
    members.axes = axes.lines; members.radius = inputs.radius;
  }
}
