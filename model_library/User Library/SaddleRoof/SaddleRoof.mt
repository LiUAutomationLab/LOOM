MT SaddleRoof {
  descriptor { usage Template; }
  naturalLanguage { summary "Saddle-roof demonstration: two MT-defined surfaces, square-pyramidal space frame, separate solid member groups and four columns to ground. Flat caps; no fused joints or Rhino/LunchBox equivalence claim."; }
  methodSignature {
    input Length width source configuration.width;
    input Length depth source configuration.depth;
    input Length elevation source configuration.elevation;
    input Length rise source configuration.rise;
    input Length layerDepth source configuration.layerDepth;
    input Length lowerRise source configuration.lowerRise;
    input Integer uDivisions source configuration.uDivisions;
    input Integer vDivisions source configuration.vDivisions;
    input Length memberRadius source configuration.memberRadius;
    input Length columnRadius source configuration.columnRadius;
    input Length groundZ source configuration.groundZ;
    output Surface roof source algorithm.upper.surface;
    output List<Solid> upperMembers source algorithm.frame.upperMembers;
    output List<Solid> lowerMembers source algorithm.frame.lowerMembers;
    output List<Solid> webMembers source algorithm.frame.webMembers;
    output List<Solid> columns source algorithm.supports.solids;
    output List<Point> supportNodes source algorithm.frame.supportNodes;
  }
  configuration {
    parameter Length width domain [0.1 m,100 m] default 20 m;
    parameter Length depth domain [0.1 m,100 m] default 20 m;
    parameter Length elevation default 8 m;
    parameter Length rise domain [0 m,100 m] default 4 m;
    parameter Length layerDepth domain [0.01 m,100 m] default 2 m;
    parameter Length lowerRise domain [0 m,100 m] default 0 m;
    parameter Integer uDivisions domain [2,12] default 4;
    parameter Integer vDivisions domain [2,12] default 4;
    parameter Length memberRadius domain [0.000001 m,1 m] default 0.08 m;
    parameter Length columnRadius domain [0.000001 m,2 m] default 0.18 m;
    parameter Length groundZ default 0 m;
  }
  algorithm {
    check inputs.layerDepth > inputs.lowerRise;
    check inputs.elevation - inputs.layerDepth > inputs.groundZ;
    module Geometry.Surfaces.SaddleSurface upper;
    module Geometry.Surfaces.SaddleSurface lower;
    module Geometry.Assembly.SolidSpaceFrame frame;
    module Geometry.Assembly.SupportColumns supports;
    upper.width = inputs.width; upper.depth = inputs.depth;
    upper.elevation = inputs.elevation; upper.rise = inputs.rise;
    lower.width = inputs.width; lower.depth = inputs.depth;
    lower.elevation = inputs.elevation - inputs.layerDepth; lower.rise = inputs.lowerRise;
    frame.upperSurface = upper.surface; frame.lowerSurface = lower.surface;
    frame.uDivisions = inputs.uDivisions; frame.vDivisions = inputs.vDivisions;
    frame.radius = inputs.memberRadius;
    supports.nodes = frame.supportNodes;
    supports.groundZ = inputs.groundZ; supports.radius = inputs.columnRadius;
  }
}
