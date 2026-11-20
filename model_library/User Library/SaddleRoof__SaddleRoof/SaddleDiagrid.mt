MT SaddleDiagrid {
  descriptor { usage Template; }
  naturalLanguage { summary "Alternating MT diagrid on a native saddle, solid straight members and columns from retained nodes to ground. Phase changes topology. General rib thickening and offset surfaces are not implemented."; }
  methodSignature {
    input Length width source configuration.width;
    input Length depth source configuration.depth;
    input Length elevation source configuration.elevation;
    input Length rise source configuration.rise;
    input Integer uDivisions source configuration.uDivisions;
    input Integer vDivisions source configuration.vDivisions;
    input Integer phase source configuration.phase;
    input Length memberRadius source configuration.memberRadius;
    input Length columnRadius source configuration.columnRadius;
    input Length groundZ source configuration.groundZ;
    output Surface roof source algorithm.roof.surface;
    output List<Solid> members source algorithm.members.solids;
    output List<Solid> columns source algorithm.supports.solids;
    output List<Point> nodes source algorithm.diagrid.nodes;
    output List<List<Integer>> nodeAddresses source algorithm.diagrid.nodeAddresses;
  }
  configuration {
    parameter Length width domain [0.1 m,100 m] default 20 m;
    parameter Length depth domain [0.1 m,100 m] default 20 m;
    parameter Length elevation default 8 m;
    parameter Length rise domain [0 m,100 m] default 4 m;
    parameter Integer uDivisions domain [1,12] default 4;
    parameter Integer vDivisions domain [1,12] default 4;
    parameter Integer phase domain [0,1] default 0;
    parameter Length memberRadius domain [0.000001 m,1 m] default 0.08 m;
    parameter Length columnRadius domain [0.000001 m,2 m] default 0.18 m;
    parameter Length groundZ default 0 m;
  }
  algorithm {
    check inputs.elevation > inputs.groundZ;
    module Geometry.Surfaces.SaddleSurface roof;
    module Geometry.Assembly.DiagridOnSurface diagrid;
    module Geometry.Solids.CylindersAlongLines members;
    module Geometry.Assembly.SupportColumns supports;
    roof.width = inputs.width; roof.depth = inputs.depth;
    roof.elevation = inputs.elevation; roof.rise = inputs.rise;
    diagrid.surface = roof.surface;
    diagrid.uDivisions = inputs.uDivisions; diagrid.vDivisions = inputs.vDivisions;
    diagrid.phase = inputs.phase;
    members.axes = diagrid.lines; members.radius = inputs.memberRadius;
    supports.nodes = diagrid.nodes;
    supports.groundZ = inputs.groundZ; supports.radius = inputs.columnRadius;
  }
}
