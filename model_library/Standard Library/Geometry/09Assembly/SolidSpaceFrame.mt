MT SolidSpaceFrame {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Square-pyramidal axes from SpaceFrameBetweenSurfaces with independent circular member constructors for the upper, lower and web groups.";
    concepts { Language.ReplaceableComponent; Engineering.StructuralMember; }
  }
  methodSignature {
    input Surface upperSurface source configuration.upperSurface;
    input Surface lowerSurface source configuration.lowerSurface;
    input Integer uDivisions source configuration.uDivisions;
    input Integer vDivisions source configuration.vDivisions;
    input Length radius source configuration.radius;
    output List<Solid> upperMembers source algorithm.upper.solids;
    output List<Solid> lowerMembers source algorithm.lower.solids;
    output List<Solid> webMembers source algorithm.web.solids;
    output List<Point> supportNodes source algorithm.frame.supportNodes;
  }
  configuration {
    parameter Surface upperSurface required;
    parameter Surface lowerSurface required;
    parameter Integer uDivisions domain [2,12] default 4;
    parameter Integer vDivisions domain [2,12] default 4;
    parameter Length radius domain [0.000001 m,10 m] default 0.08 m;
  }
  algorithm {
    module Geometry.Assembly.SpaceFrameBetweenSurfaces frame;
    replaceable module Geometry.Interfaces.AxisMembersConstructor upper default Geometry.Solids.CylindersAlongLines;
    replaceable module Geometry.Interfaces.AxisMembersConstructor lower default Geometry.Solids.CylindersAlongLines;
    replaceable module Geometry.Interfaces.AxisMembersConstructor web default Geometry.Solids.CylindersAlongLines;
    frame.upperSurface = inputs.upperSurface; frame.lowerSurface = inputs.lowerSurface;
    frame.uDivisions = inputs.uDivisions; frame.vDivisions = inputs.vDivisions;
    upper.axes = frame.upperLines; upper.radius = inputs.radius;
    lower.axes = frame.lowerLines; lower.radius = inputs.radius;
    web.axes = frame.webLines; web.radius = inputs.radius;
  }
}
