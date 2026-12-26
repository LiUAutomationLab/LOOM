MT ScBlock {
  descriptor { version "0.1"; usage Template; }
  about { summary "A box between two opposite corners, with a material: housings, brackets, plates, pads and the bodies of small parts."; }
  outputs {
    value Length x1 source parameters.x1; value Length y1 source parameters.y1; value Length z1 source parameters.z1;
    value Length x2 source parameters.x2; value Length y2 source parameters.y2; value Length z2 source parameters.z2;
    value String material source parameters.material;
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter Length x1 default 0 m; parameter Length y1 default 0 m; parameter Length z1 default 0 m;
    parameter Length x2 default 0.01 m; parameter Length y2 default 0.01 m; parameter Length z2 default 0.01 m;
    parameter String material default "ABS Plastic";
  }
  steps {
    module Geometry.Points.PointXYZ corner;
    corner.x = inputs.x1;
    corner.y = inputs.y1;
    corner.z = inputs.z1;
    module Geometry.Solids.Box body;
    body.corner = corner.point;
    body.sizeX = inputs.x2 - inputs.x1;
    body.sizeY = inputs.y2 - inputs.y1;
    body.sizeZ = inputs.z2 - inputs.z1;
    module Geometry.Operations.AssignMaterial tagged; tagged.solid = body.solid; tagged.material = inputs.material;
  }
}
