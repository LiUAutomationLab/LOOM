MT Block {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Axis-aligned box part with a material: the building block for chips, boards, flex cables, magnets and sensors."; }
  methodSignature {
    value Length x source configuration.x; value Length y source configuration.y; value Length z source configuration.z;
    value Length sx source configuration.sx; value Length sy source configuration.sy; value Length sz source configuration.sz;
    value String material source configuration.material;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length sx domain [0.00001 m,10 m] default 0.01 m;
    parameter Length sy domain [0.00001 m,10 m] default 0.01 m;
    parameter Length sz domain [0.00001 m,10 m] default 0.001 m;
    parameter String material default "ABS Plastic";
  }
  algorithm {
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
