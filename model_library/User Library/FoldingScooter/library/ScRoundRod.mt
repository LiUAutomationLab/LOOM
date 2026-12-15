MT ScRoundRod {
  descriptor { version "0.2"; usage Template; }
  about { summary "A round rod from one point to another with both end rims rounded by the radius edge. Used for grips and domes."; }
  outputs {
    value Length x1 source parameters.x1; value Length y1 source parameters.y1; value Length z1 source parameters.z1;
    value Length x2 source parameters.x2; value Length y2 source parameters.y2; value Length z2 source parameters.z2;
    value Length radius source parameters.radius;
    value Length edge source parameters.edge;
    value String material source parameters.material;
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter Length x1 default 0 m; parameter Length y1 default 0 m; parameter Length z1 default 0 m;
    parameter Length x2 default 1 m; parameter Length y2 default 0 m; parameter Length z2 default 0 m;
    parameter Length radius domain [0.0001 m,10 m] default 0.01 m;
    parameter Length edge domain [0.00005 m,0.05 m] default 0.002 m;
    parameter String material default "Steel";
  }
  steps {
    module Geometry.Points.PointXYZ a;
    module Geometry.Points.PointXYZ b;
    module Geometry.Curves.TwoPointLine axis;
    module Geometry.Solids.Cylinder body;
    module Geometry.Operations.FilletEdges soft;
    module Geometry.Operations.AssignMaterial tagged;
    a.x = inputs.x1; a.y = inputs.y1; a.z = inputs.z1;
    b.x = inputs.x2; b.y = inputs.y2; b.z = inputs.z2;
    axis.startPoint = a.point; axis.endPoint = b.point;
    body.axis = axis.line; body.radius = inputs.radius;
    soft.solid = body.solid; soft.selector = "circular"; soft.radius = inputs.edge;
    tagged.solid = soft.solid; tagged.material = inputs.material;
  }
}
