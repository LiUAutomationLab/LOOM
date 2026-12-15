MT SolidSpaceFrame {
  descriptor { usage Template; }
  about { summary "Reusable square-pyramidal axes and three independently exported groups of native flat-capped members. Connectivity is supplied by the SpaceFrameBetweenSurfaces MT."; useWhen "Use it to generate a complete square-pyramidal space frame with upper, lower, and web members between two surfaces."; }
  outputs {
    output List<Solid> upperMembers source steps.upper.solids;
    output List<Solid> lowerMembers source steps.lower.solids;
    output List<Solid> webMembers source steps.web.solids;
    output List<Point> supportNodes source steps.frame.supportNodes;
  }
  parameters {
    parameter Surface upperSurface required;
    parameter Surface lowerSurface required;
    parameter Integer uDivisions domain [2,12] default 4;
    parameter Integer vDivisions domain [2,12] default 4;
    parameter Length radius domain [0.000001 m,10 m] default 0.08 m;
  }
  steps {
    module Geometry.Assembly.SpaceFrameBetweenSurfaces frame;
    module Geometry.Solids.CylindersAlongLines upper;
    module Geometry.Solids.CylindersAlongLines lower;
    module Geometry.Solids.CylindersAlongLines web;
    frame.upperSurface = inputs.upperSurface; frame.lowerSurface = inputs.lowerSurface;
    frame.uDivisions = inputs.uDivisions; frame.vDivisions = inputs.vDivisions;
    upper.axes = frame.upperLines; upper.radius = inputs.radius;
    lower.axes = frame.lowerLines; lower.radius = inputs.radius;
    web.axes = frame.webLines; web.radius = inputs.radius;
  }
}
