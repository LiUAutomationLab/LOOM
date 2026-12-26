MT AddBlock {
  descriptor { version "0.1"; usage Template; }
  about { summary "Joins a box to a solid: the box is given by its lowest corner (x, y, z) and three sizes and must overlap the solid. One statement per divider wall, lip, tab or pad. Material is kept."; }
  outputs {
    value Solid solid source parameters.solid;
    value Length x source parameters.x;
    value Length y source parameters.y;
    value Length z source parameters.z;
    output Solid solid source steps.joined.solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Length x default 0 mm; parameter Length y default 0 mm; parameter Length z default 0 mm;
    parameter Length sizeX domain [0.000001 m,10 m] default 10 mm;
    parameter Length sizeY domain [0.000001 m,10 m] default 10 mm;
    parameter Length sizeZ domain [0.000001 m,10 m] default 10 mm;
  }
  steps {
    module Geometry.Points.PointXYZ corner;
    corner.x = inputs.x; corner.y = inputs.y; corner.z = inputs.z;
    module Geometry.Solids.Box block;
    block.corner = corner.point;
    block.sizeX = inputs.sizeX; block.sizeY = inputs.sizeY; block.sizeZ = inputs.sizeZ;
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = inputs.solid;
    joined.tool = block.solid;
  }
}
