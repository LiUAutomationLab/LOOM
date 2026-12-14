MT Ball {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  naturalLanguage { summary "Native sphere at a coordinate: lugs, bolt heads, bearings, hubs."; }
  methodSignature {
    value Length x source configuration.x; value Length y source configuration.y; value Length z source configuration.z;
    value Length radius source configuration.radius;
    value String material source configuration.material;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length radius domain [0.0001 m,10 m] default 0.01 m;
    parameter String material default "Steel";
  }
  algorithm {
    module Geometry.Points.PointXYZ c;
    module Geometry.Solids.Sphere body;
    module Geometry.Operations.AssignMaterial tagged;
    c.x = inputs.x; c.y = inputs.y; c.z = inputs.z;
    body.center = c.point; body.radius = inputs.radius;
    tagged.solid = body.solid; tagged.material = inputs.material;
  }
}
