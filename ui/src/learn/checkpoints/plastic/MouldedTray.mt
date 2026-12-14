MT MouldedTray {
  descriptor { usage Template; }
  naturalLanguage { summary "The tray with 2 degrees of draft on its sides, so it can leave the mould, and a screw boss on the floor."; }
  methodSignature {
    value Length wall source configuration.wall;
    value Angle draft source configuration.draft;
    output Solid tray source algorithm.plastic.solid;
  }
  configuration {
    parameter Length wall domain [1 mm,5 mm] default 2 mm;
    parameter Angle draft domain [0.5 deg,10 deg] default 2 deg;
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
    module Geometry.Planes.StandardPlane flat;
    flat.orientation = "XY";
    module Geometry.Operations.DraftFaces leaning;
    leaning.solid = block.solid;
    leaning.selector = "vertical";
    leaning.angle = inputs.draft;
    leaning.neutral = flat.plane;
    module Geometry.Operations.ShellSolid hollow;
    hollow.solid = leaning.solid;
    hollow.thickness = inputs.wall;
    hollow.open = "top";
    module Geometry.Operations.Boss post;
    post.solid = hollow.solid;
    post.x = 40 mm;
    post.y = 25 mm;
    post.z = inputs.wall;
    post.diameter = 8 mm;
    post.height = 12 mm;
    post.holeDiameter = 3 mm;
    post.holeDepth = 10 mm;
    module Geometry.Operations.AssignMaterial plastic;
    plastic.solid = post.solid;
    plastic.material = "ABS Plastic";
  }
}
