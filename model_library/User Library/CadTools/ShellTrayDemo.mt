MT ShellTrayDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "Enclosure tray: a block hollowed to a wall thickness with its top open (ShellSolid), then drilled with a round hole through the floor (HoleSolid). The direct-modelling equivalent of the shell and hole features of a feature-tree CAD tool, each one a module call that the 3D tools can write."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.fillet_4.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,2 m] default 0.12 m;
    parameter Length width domain [0.02 m,2 m] default 0.08 m;
    parameter Length height domain [0.02 m,2 m] default 0.04 m;
    parameter Length wall domain [0.0005 m,0.02 m] default 0.003 m;
    parameter Length holeDiameter domain [0.001 m,0.05 m] default 0.012 m;
  }
  algorithm {
    check inputs.wall * 2 < inputs.width;
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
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
    module Geometry.Operations.FilletEdges fillet_1;
    fillet_1.solid = drilled.solid;
    fillet_1.radius = 5 mm;
    fillet_1.at = [Pick(28.898 mm, 80 mm, 0 mm, -1, 0, 0)];
    module Geometry.Operations.FilletEdges fillet_2;
    fillet_2.solid = fillet_1.solid;
    fillet_2.radius = 2mm;
    fillet_2.at = [Pick(55.28 mm, 77 mm, 3 mm, -1, 0, 0)];
    module Geometry.Operations.FilletEdges fillet_3;
    fillet_3.solid = fillet_2.solid;
    fillet_3.radius = 1 mm;
    fillet_3.at = [Pick(49.587 mm, 3 mm, 40 mm, 1, 0, 0)];
    module Geometry.Operations.FilletEdges fillet_4;
    fillet_4.solid = fillet_3.solid;
    fillet_4.radius = 1 mm;
    fillet_4.at = [Pick(120 mm, 45.892 mm, 40 mm, 0, -1, 0)];
  }
}
