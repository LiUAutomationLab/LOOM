MT Taper {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  naturalLanguage { summary "Solid tapered cylinder (cone frustum) between two coordinates with a start and end radius and a material: cranks, fork blades, stems and lamp housings."; }
  methodSignature {
    value Length x1 source configuration.x1; value Length y1 source configuration.y1; value Length z1 source configuration.z1;
    value Length x2 source configuration.x2; value Length y2 source configuration.y2; value Length z2 source configuration.z2;
    value Length radius1 source configuration.radius1;
    value Length radius2 source configuration.radius2;
    value String material source configuration.material;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length x1 default 0 m; parameter Length y1 default 0 m; parameter Length z1 default 0 m;
    parameter Length x2 default 1 m; parameter Length y2 default 0 m; parameter Length z2 default 0 m;
    parameter Length radius1 domain [0 m,10 m] default 0.02 m;
    parameter Length radius2 domain [0 m,10 m] default 0.01 m;
    parameter String material default "Steel";
  }
  algorithm {
    module Geometry.Points.PointXYZ a;
    module Geometry.Points.PointXYZ b;
    module Geometry.Curves.TwoPointLine axis;
    module Geometry.Solids.Cone body;
    module Geometry.Operations.AssignMaterial tagged;
    a.x = inputs.x1; a.y = inputs.y1; a.z = inputs.z1;
    b.x = inputs.x2; b.y = inputs.y2; b.z = inputs.z2;
    axis.startPoint = a.point; axis.endPoint = b.point;
    body.axis = axis.line; body.radiusStart = inputs.radius1; body.radiusEnd = inputs.radius2;
    tagged.solid = body.solid; tagged.material = inputs.material;
  }
}
