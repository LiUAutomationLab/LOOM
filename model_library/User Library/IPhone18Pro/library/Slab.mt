MT Slab {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "Rounded-rectangle slab: a true corner-radius outline extruded upward (+z) from z."; }
  methodSignature {
    value Length cx source configuration.cx; value Length cy source configuration.cy; value Length z source configuration.z;
    value Length width source configuration.width; value Length height source configuration.height;
    value Length radius source configuration.radius; value Length thickness source configuration.thickness;
    value String material source configuration.material;
    output Solid solid source algorithm.tagged.solid;
  }
  configuration {
    parameter Length cx default 0 m; parameter Length cy default 0 m; parameter Length z default 0 m;
    parameter Length width domain [0.002 m,10 m] default 0.07 m;
    parameter Length height domain [0.002 m,10 m] default 0.15 m;
    parameter Length radius domain [0.001 m,5 m] default 0.01 m;
    parameter Length thickness domain [0.00001 m,10 m] default 0.001 m;
    parameter String material default "Glass";
  }
  algorithm {
    module Geometry.Profiles.RoundedRectangleProfile outline;
    module Geometry.Points.PointXYZ origin;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    module Geometry.Solids.ExtrudeClosedProfile body;
    module Geometry.Operations.AssignMaterial tagged;
    outline.centerX = inputs.cx; outline.centerY = inputs.cy; outline.centerZ = inputs.z;
    outline.ux = 1;
    outline.uy = 0;
    outline.uz = 0;
    outline.vx = 0;
    outline.vy = 1;
    outline.vz = 0;
    outline.width = inputs.width;
    outline.height = inputs.height;
    outline.cornerRadius = inputs.radius;
    outline.cornerSegments = 12;
    origin.x = inputs.cx; origin.y = inputs.cy; origin.z = inputs.z;
    plane.point = origin.point;
    plane.nx = 0;
    plane.ny = 0;
    plane.nz = 1;
    body.profile = outline.profile; body.plane = plane.plane; body.distance = inputs.thickness;
    tagged.solid = body.solid; tagged.material = inputs.material;
  }
}
