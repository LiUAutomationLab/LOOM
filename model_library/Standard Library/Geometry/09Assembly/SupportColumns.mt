MT SupportColumns {
  descriptor { usage Template; }
  naturalLanguage { summary "MT-authored vertical support axes and native flat-capped circular column solids ending at a common ground elevation. No structural capacity or fused connection is claimed."; }
  methodSignature {
    input List<Point> nodes source configuration.nodes;
    input Length groundZ source configuration.groundZ;
    input Length radius source configuration.radius;
    output List<Line> axes source algorithm.axes.lines;
    output List<Solid> solids source algorithm.members.solids;
  }
  configuration {
    parameter List<Point> nodes required;
    parameter Length groundZ default 0 m;
    parameter Length radius domain [0.000001 m,10 m] default 0.18 m;
  }
  algorithm {
    module Geometry.Curves.VerticalLinesToElevation axes;
    module Geometry.Solids.CylindersAlongLines members;
    axes.nodes = inputs.nodes; axes.groundZ = inputs.groundZ;
    members.axes = axes.lines; members.radius = inputs.radius;
  }
}
