MT ScRoundBlock {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A box between two opposite corners with every edge rounded by a radius, and a material: moulded housings, the display, the battery shell. The radius must be less than half the smallest side."; }
  methodSignature {
    value Length x1 source configuration.x1; value Length y1 source configuration.y1; value Length z1 source configuration.z1;
    value Length x2 source configuration.x2; value Length y2 source configuration.y2; value Length z2 source configuration.z2;
    value Length radius source configuration.radius;
    value String material source configuration.material;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length x1 default 0 m; parameter Length y1 default 0 m; parameter Length z1 default 0 m;
    parameter Length x2 default 0.02 m; parameter Length y2 default 0.02 m; parameter Length z2 default 0.02 m;
    parameter Length radius domain [0.0002 m,0.1 m] default 0.002 m;
    parameter String material default "ABS Plastic";
  }
  algorithm {
    module Geometry.Points.PointXYZ corner;
    corner.x = inputs.x1;
    corner.y = inputs.y1;
    corner.z = inputs.z1;
    module Geometry.Solids.Box body;
    body.corner = corner.point;
    body.sizeX = inputs.x2 - inputs.x1;
    body.sizeY = inputs.y2 - inputs.y1;
    body.sizeZ = inputs.z2 - inputs.z1;
    module Geometry.Operations.FilletEdges soft;
    soft.solid = body.solid;
    soft.radius = inputs.radius;
    soft.selector = "all";
    module Geometry.Operations.AssignMaterial tagged; tagged.solid = soft.solid; tagged.material = inputs.material;
  }
}
