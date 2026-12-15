MT Ball {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  about { summary "Native sphere at a coordinate: lugs, bolt heads, bearings, hubs."; }
  outputs {
    value Length x source parameters.x; value Length y source parameters.y; value Length z source parameters.z;
    value Length radius source parameters.radius;
    value String material source parameters.material;
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length radius domain [0.0001 m,10 m] default 0.01 m;
    parameter String material default "Steel";
  }
  steps {
    module Geometry.Points.PointXYZ c;
    module Geometry.Solids.Sphere body;
    module Geometry.Operations.AssignMaterial tagged;
    c.x = inputs.x; c.y = inputs.y; c.z = inputs.z;
    body.center = c.point; body.radius = inputs.radius;
    tagged.solid = body.solid; tagged.material = inputs.material;
  }
}
