MT Block {
  descriptor { version "0.1"; usage Template; }
  about { summary "Axis-aligned box part with a material: the building block for chips, boards, flex cables, magnets and sensors."; }
  outputs {
    value Length x source parameters.x; value Length y source parameters.y; value Length z source parameters.z;
    value Length sx source parameters.sx; value Length sy source parameters.sy; value Length sz source parameters.sz;
    value String material source parameters.material;
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length sx domain [0.00001 m,10 m] default 0.01 m;
    parameter Length sy domain [0.00001 m,10 m] default 0.01 m;
    parameter Length sz domain [0.00001 m,10 m] default 0.001 m;
    parameter String material default "ABS Plastic";
  }
  steps {
    module Geometry.Points.PointXYZ c;
    module Geometry.Solids.Box body;
    module Geometry.Operations.AssignMaterial tagged;
    c.x = inputs.x; c.y = inputs.y; c.z = inputs.z;
    body.corner = c.point;
    body.sizeX = inputs.sx;
    body.sizeY = inputs.sy;
    body.sizeZ = inputs.sz;
    tagged.solid = body.solid; tagged.material = inputs.material;
  }
}
