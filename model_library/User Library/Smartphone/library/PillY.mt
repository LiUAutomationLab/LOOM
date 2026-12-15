MT PillY {
  descriptor { version "0.1"; usage Template; }
  about { summary "Stadium (pill) cross-section in the x-z plane extruded along +y from start: the USB-C opening and shell. length runs along x, height along z."; }
  outputs {
    value Length cx source parameters.cx; value Length start source parameters.start; value Length cz source parameters.cz;
    value Length length source parameters.length; value Length height source parameters.height;
    value Length depth source parameters.depth;
    value String material source parameters.material;
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter Length cx default 0 m; parameter Length start default 0 m; parameter Length cz default 0.004375 m;
    parameter Length length domain [0.0001 m,10 m] default 0.01 m;
    parameter Length height domain [0.0001 m,10 m] default 0.003 m;
    parameter Length depth domain [0.00001 m,10 m] default 0.001 m;
    parameter String material default "Steel";
  }
  steps {
    module Geometry.Profiles.RoundedRectangleProfile outline;
    module Geometry.Points.PointXYZ origin;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    module Geometry.Solids.ExtrudeClosedProfile body;
    module Geometry.Operations.AssignMaterial tagged;
    outline.centerX = inputs.cx; outline.centerY = inputs.start; outline.centerZ = inputs.cz;
    outline.ux = 1;
    outline.uy = 0;
    outline.uz = 0;
    outline.vx = 0;
    outline.vy = 0;
    outline.vz = 1;
    outline.width = inputs.length;
    outline.height = inputs.height;
    outline.cornerRadius = inputs.height / 2 - 0.00002 m;
    outline.cornerSegments = 8;
    origin.x = inputs.cx; origin.y = inputs.start; origin.z = inputs.cz;
    plane.point = origin.point;
    plane.nx = 0;
    plane.ny = 1;
    plane.nz = 0;
    body.profile = outline.profile; body.plane = plane.plane; body.distance = inputs.depth;
    tagged.solid = body.solid; tagged.material = inputs.material;
  }
}
