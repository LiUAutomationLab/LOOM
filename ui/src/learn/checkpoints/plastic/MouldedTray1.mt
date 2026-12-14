MT MouldedTray {
  descriptor { usage Template; }
  naturalLanguage { summary "A plastic tray, 80 by 50 by 25 millimetres, shelled to a 2 millimetre wall, open at the top, in ABS."; }
  methodSignature {
    value Length wall source configuration.wall;
    output Solid tray source algorithm.plastic.solid;
  }
  configuration {
    parameter Length wall domain [1 mm,5 mm] default 2 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Solids.Box block;
    block.corner = origin.point;
    block.sizeX = 80 mm;
    block.sizeY = 50 mm;
    block.sizeZ = 25 mm;
    module Geometry.Operations.ShellSolid hollow;
    hollow.solid = block.solid;
    hollow.thickness = inputs.wall;
    hollow.open = "top";
    module Geometry.Operations.AssignMaterial plastic;
    plastic.solid = hollow.solid;
    plastic.material = "ABS Plastic";
  }
}
