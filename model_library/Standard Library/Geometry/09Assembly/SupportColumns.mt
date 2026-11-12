MT SupportColumns {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Vertical support axes ending at a common ground elevation. The circular member constructor can supply solid or tubular columns.";
    concepts { Language.ReplaceableComponent; Engineering.StructuralMember; }
  }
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
    replaceable module Geometry.Interfaces.AxisMembersConstructor members default Geometry.Solids.CylindersAlongLines;
    axes.nodes = inputs.nodes; axes.groundZ = inputs.groundZ;
    members.axes = axes.lines; members.radius = inputs.radius;
  }
}
