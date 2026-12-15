MT ShellTrayDemo {
  descriptor { version "0.1"; usage Instance; }
  about { summary "Enclosure tray: a block hollowed to a wall thickness with its top open (ShellSolid), then drilled with a round hole through the floor (HoleSolid), and its outer bottom edge, inside floor edge and both rim edges rounded (FilletEdges). The direct-modelling equivalent of the shell and hole features of a feature-tree CAD tool, each one a module call that the 3D tools can write."; }
  outputs {
    output Solid solid source steps.rimOutsideRound.solid;
  }
  parameters {
    parameter Length length domain [0.02 m,2 m] default 0.12 m;
    parameter Length width domain [0.02 m,2 m] default 0.08 m;
    parameter Length height domain [0.02 m,2 m] default 0.04 m;
    parameter Length wall domain [0.0005 m,0.02 m] default 0.003 m;
    parameter Length holeDiameter domain [0.001 m,0.05 m] default 0.012 m;
  }
  steps {
    check inputs.wall * 2 < inputs.width;
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    // Block with rounded vertical corners, hollowed open at the top, drilled through the floor centre.
    module Geometry.Solids.Box block;
    block.corner = origin.point;
    block.sizeX = inputs.length;
    block.sizeY = inputs.width;
    block.sizeZ = inputs.height;
    module Geometry.Operations.FilletEdges rounded;
    rounded.solid = block.solid;
    rounded.radius = inputs.wall * 2;
    rounded.selector = "parallel-z";
    module Geometry.Operations.ShellSolid tray;
    tray.solid = rounded.solid;
    tray.thickness = inputs.wall;
    tray.open = "top";
    module Geometry.Operations.HoleSolid drilled;
    drilled.solid = tray.solid;
    drilled.x = inputs.length / 2;
    drilled.y = inputs.width / 2;
    drilled.z = inputs.wall;
    drilled.diameter = inputs.holeDiameter;
    drilled.depth = inputs.wall * 3;
    // Edge rounds, each picked at a point on its edge that follows the size: the outer bottom edge (5 mm),
    // the inside floor edge (2/3 of the wall) and the inner and outer rim edges (1/3 of the wall).
    // Each edge runs tangent round the rounded corners, so one point rounds the whole loop.
    module Geometry.Operations.FilletEdges floorRound;
    floorRound.solid = drilled.solid;
    floorRound.radius = 5 mm;
    floorRound.at = [Pick(inputs.length / 2, inputs.width, 0 m)];
    module Geometry.Operations.FilletEdges floorInsideRound;
    floorInsideRound.solid = floorRound.solid;
    floorInsideRound.radius = inputs.wall * 2 / 3;
    floorInsideRound.at = [Pick(inputs.length / 2, inputs.width - inputs.wall, inputs.wall)];
    module Geometry.Operations.FilletEdges rimInsideRound;
    rimInsideRound.solid = floorInsideRound.solid;
    rimInsideRound.radius = inputs.wall / 3;
    rimInsideRound.at = [Pick(inputs.length / 2, inputs.wall, inputs.height)];
    module Geometry.Operations.FilletEdges rimOutsideRound;
    rimOutsideRound.solid = rimInsideRound.solid;
    rimOutsideRound.radius = inputs.wall / 3;
    rimOutsideRound.at = [Pick(inputs.length, inputs.width / 2, inputs.height)];
  }
}
