MT Tyre {
  // A part of the RoadBike: drawn round the origin with its axle along Y, like the Wheel it is fitted to.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A 28 mm (700x28C) clincher road tyre: a round casing 1.5 mm thick, open toward the hub, standing on the tops of the rim's two hooks (seat above the rim bed, 6 mm on Wheel.mt). Its section is a circle of the tyre's width cut off at the hooks; the beads inside the rim are not drawn."; }

  outputs {
    output Solid solid source steps.tyre.solid;
  }

  parameters {
    parameter Length radius domain [0.25 m,0.4 m] default 0.34 m;
    parameter Length width domain [0.02 m,0.05 m] default 0.028 m;
    parameter Length casing domain [0.0008 m,0.004 m] default 0.0015 m;
    parameter Length seat domain [0.002 m,0.012 m] default 0.006 m;
  }

  steps {
    module Geometry.Points.PointXYZ centre;
    centre.x = 0 m; centre.y = 0 m; centre.z = 0 m;
    module Geometry.Solids.Torus outside;
    outside.center = centre.point; outside.nx = 0; outside.ny = 1; outside.nz = 0;
    outside.majorRadius = inputs.radius - inputs.width * 0.5; outside.minorRadius = inputs.width * 0.5;
    module Geometry.Solids.Torus air;
    air.center = centre.point; air.nx = 0; air.ny = 1; air.nz = 0;
    air.majorRadius = inputs.radius - inputs.width * 0.5; air.minorRadius = inputs.width * 0.5 - inputs.casing;
    // everything nearer the axle than the rim's hook tops is cut away: the casing is open there and stands on the hooks
    module Geometry.Points.PointXYZ cutBase;
    cutBase.x = 0 m; cutBase.y = 0 m - inputs.width; cutBase.z = 0 m;
    module Geometry.Solids.CylinderAt insideHooks;
    insideHooks.base = cutBase.point; insideHooks.direction = "Y"; insideHooks.height = inputs.width * 2;
    insideHooks.radius = inputs.radius - inputs.width + inputs.seat;
    module Geometry.Boolean.BooleanDifference casingOnly;
    casingOnly.target = outside.solid; casingOnly.tool = air.solid; casingOnly.tools = [insideHooks.solid];
    module Geometry.Operations.AssignMaterial rubber;
    rubber.solid = casingOnly.solid; rubber.material = "Natural Rubber"; rubber.colour = "#161617";
    module Geometry.Operations.SetProperty tyre;
    tyre.solid = rubber.solid; tyre.name = "Name"; tyre.value = "Tyre 700x28C";
  }
}