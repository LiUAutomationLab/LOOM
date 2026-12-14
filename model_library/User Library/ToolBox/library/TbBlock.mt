MT TbBlock {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A box given by the coordinates of its lowest corner (x, y, z) and its three sizes: Point and Box in one statement, for parts that are assembled from many small blocks (walls, dividers, lips, tabs)."; }
  methodSignature {
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    values configuration;
    output Solid solid source algorithm.block.solid;
  }
  configuration {
    parameter Length x default 0 mm; parameter Length y default 0 mm; parameter Length z default 0 mm;
    parameter Length sizeX domain [0.000001 m,10 m] default 10 mm;
    parameter Length sizeY domain [0.000001 m,10 m] default 10 mm;
    parameter Length sizeZ domain [0.000001 m,10 m] default 10 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ corner;
    corner.x = inputs.x; corner.y = inputs.y; corner.z = inputs.z;
    module Geometry.Solids.Box block;
    block.corner = corner.point;
    block.sizeX = inputs.sizeX; block.sizeY = inputs.sizeY; block.sizeZ = inputs.sizeZ;
  }
}
