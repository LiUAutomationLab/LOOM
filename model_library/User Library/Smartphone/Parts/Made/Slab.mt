MT Slab {
  descriptor { version "0.2"; usage Template; }
  about { summary "Rounded-rectangle slab: a true corner-radius outline extruded upward (+z) from z."; }
  outputs {
    value Length cx source parameters.cx; value Length cy source parameters.cy; value Length z source parameters.z;
    value Length width source parameters.width; value Length height source parameters.height;
    value Length radius source parameters.radius; value Length thickness source parameters.thickness;
    value String material source parameters.material;
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter Length cx default 0 m; parameter Length cy default 0 m; parameter Length z default 0 m;
    parameter Length width domain [0.002 m,10 m] default 0.07 m;
    parameter Length height domain [0.002 m,10 m] default 0.15 m;
    parameter Length radius domain [0.001 m,5 m] default 0.01 m;
    parameter Length thickness domain [0.00001 m,10 m] default 0.001 m;
    parameter String material default "Glass";
  }
  steps {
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
