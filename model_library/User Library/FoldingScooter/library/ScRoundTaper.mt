MT ScRoundTaper {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A tapered rod (a cone or cylinder) from one point to another with both end rims rounded by the radius edge. Used for leg ends, housings and levers."; }
  methodSignature {
    value Length x1 source configuration.x1; value Length y1 source configuration.y1; value Length z1 source configuration.z1;
    value Length x2 source configuration.x2; value Length y2 source configuration.y2; value Length z2 source configuration.z2;
    value Length radius1 source configuration.radius1;
    value Length radius2 source configuration.radius2;
    value Length edge source configuration.edge;
    value String material source configuration.material;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length x1 default 0 m; parameter Length y1 default 0 m; parameter Length z1 default 0 m;
    parameter Length x2 default 1 m; parameter Length y2 default 0 m; parameter Length z2 default 0 m;
    parameter Length radius1 domain [0 m,10 m] default 0.02 m;
    parameter Length radius2 domain [0 m,10 m] default 0.01 m;
    parameter Length edge domain [0.00005 m,0.05 m] default 0.001 m;
    parameter String material default "Steel";
  }
  algorithm {
    module Geometry.Points.PointXYZ a;
    module Geometry.Points.PointXYZ b;
    module Geometry.Curves.TwoPointLine axis;
    module Geometry.Solids.Cone body;
    module Geometry.Operations.FilletEdges soft;
    module Geometry.Operations.AssignMaterial tagged;
    a.x = inputs.x1; a.y = inputs.y1; a.z = inputs.z1;
    b.x = inputs.x2; b.y = inputs.y2; b.z = inputs.z2;
    axis.startPoint = a.point; axis.endPoint = b.point;
    body.axis = axis.line; body.radiusStart = inputs.radius1; body.radiusEnd = inputs.radius2;
    soft.solid = body.solid; soft.selector = "circular"; soft.radius = inputs.edge;
    tagged.solid = soft.solid; tagged.material = inputs.material;
  }
}
