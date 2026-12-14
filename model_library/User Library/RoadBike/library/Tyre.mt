MT Tyre {
  // A part of the RoadBike: drawn round the origin with its axle along Y, like the Wheel it is fitted to.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 28 mm road tyre: a torus round the axle hollowed to a 1.5 mm casing, seated on the rim's bead."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.tyre.solid;
  }

  configuration {
    parameter Length radius domain [0.25 m,0.4 m] default 0.34 m;
    parameter Length width domain [0.02 m,0.05 m] default 0.028 m;
    parameter Length casing domain [0.0008 m,0.004 m] default 0.0015 m;
  }

  algorithm {
    module Geometry.Points.PointXYZ centre;
    centre.x = 0 m; centre.y = 0 m; centre.z = 0 m;
    module Geometry.Solids.Torus outside;
    outside.center = centre.point; outside.nx = 0; outside.ny = 1; outside.nz = 0;
    outside.majorRadius = inputs.radius - inputs.width * 0.5; outside.minorRadius = inputs.width * 0.5;
    module Geometry.Solids.Torus air;
    air.center = centre.point; air.nx = 0; air.ny = 1; air.nz = 0;
    air.majorRadius = inputs.radius - inputs.width * 0.5; air.minorRadius = inputs.width * 0.5 - inputs.casing;
    module Geometry.Boolean.BooleanDifference casingOnly;
    casingOnly.target = outside.solid; casingOnly.tool = air.solid;
    module Geometry.Operations.AssignMaterial tyre;
    tyre.solid = casingOnly.solid; tyre.material = "Natural Rubber";
  }
}
