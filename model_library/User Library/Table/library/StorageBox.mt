MT StorageBox {
  // A part of the TableAssembly: drawn with one bottom corner at the origin.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A plain ABS plastic storage box, 200 x 200 x 100 mm."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.plastic.solid;
  }

  configuration {
    parameter Length sizeX domain [0.01 m,2 m] default 0.2 m;
    parameter Length sizeY domain [0.01 m,2 m] default 0.2 m;
    parameter Length sizeZ domain [0.01 m,2 m] default 0.1 m;
  }

  algorithm {
    module Geometry.Points.PointXYZ corner;
    corner.x = 0 m; corner.y = 0 m; corner.z = 0 m;
    module Geometry.Solids.Box block;
    block.corner = corner.point;
    block.sizeX = inputs.sizeX; block.sizeY = inputs.sizeY; block.sizeZ = inputs.sizeZ;

    module Geometry.Operations.AssignMaterial plastic;
    plastic.solid = block.solid;
    plastic.material = "ABS Plastic";
  }
}
