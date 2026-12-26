MT RearLight {
  // A part of the RoadBike: drawn in the Seatpost's frame, moved down to its own middle: the post's axis on z, x forward.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A battery rear light on the 27.2 mm seatpost: a moulded band and lamp housing in one, with a red lens (the red rear reflector is behind it) set into the back. The beam points level to the rear whatever the seat angle. Bodies, in order: housing with its band, lens."; }

  outputs {
    output List<Solid> solids source steps.parts;
  }

  parameters {
    parameter Angle seatAngle domain [70 deg,76 deg] default 73.5 deg;
  }

  steps {
    // the level rearward direction, seen from the post's leaning frame
    let Real rx = 0 - sin(inputs.seatAngle);
    let Real rz = cos(inputs.seatAngle);

    // ---- band round the post, and the lamp out of its back
    module Geometry.Solids.HollowTube band;
    band.x1 = 0 m; band.y1 = 0 m; band.z1 = -0.007 m;
    band.x2 = 0 m; band.y2 = 0 m; band.z2 = 0.007 m;
    band.radius = 0.0171 m; band.wall = 0.0035 m;
    module Geometry.Points.PointXYZ lampStart;
    lampStart.x = 0.012 m * rx; lampStart.y = 0 m; lampStart.z = 0.012 m * rz;
    module Geometry.Solids.CylinderAt lamp;
    lamp.base = lampStart.point; lamp.direction = "vector"; lamp.dx = rx; lamp.dy = 0; lamp.dz = rz;
    lamp.height = 0.024 m; lamp.radius = 0.013 m;
    module Geometry.Boolean.BooleanUnion moulded;
    moulded.target = band.solid; moulded.tool = lamp.solid;
    module Geometry.Points.PointXYZ boreStart;
    boreStart.x = 0 m; boreStart.y = 0 m; boreStart.z = -0.03 m;
    module Geometry.Solids.CylinderAt bore;
    bore.base = boreStart.point; bore.direction = "Z"; bore.height = 0.06 m; bore.radius = 0.0136 m;

    // ---- the lens: 22 mm across, 3 mm thick, 2 mm of it in a recess in the lamp's back
    module Geometry.Points.PointXYZ lensStart;
    lensStart.x = 0.034 m * rx; lensStart.y = 0 m; lensStart.z = 0.034 m * rz;
    module Geometry.Solids.CylinderAt lensBlank;
    lensBlank.base = lensStart.point; lensBlank.direction = "vector"; lensBlank.dx = rx; lensBlank.dy = 0; lensBlank.dz = rz;
    lensBlank.height = 0.003 m; lensBlank.radius = 0.011 m;
    module Geometry.Boolean.BooleanDifference recessed;
    recessed.target = moulded.solid; recessed.tool = bore.solid; recessed.tools = [lensBlank.solid];

    module Geometry.Operations.AssignMaterial housingMade;
    housingMade.solid = recessed.solid; housingMade.material = "ABS Plastic"; housingMade.colour = "#1b1c1e";
    module Geometry.Operations.SetProperty housing;
    housing.solid = housingMade.solid; housing.name = "Name"; housing.value = "Rear light";
    module Geometry.Operations.AssignMaterial lensMade;
    lensMade.solid = lensBlank.solid; lensMade.material = "Polycarbonate"; lensMade.colour = "#c01f26";
    module Geometry.Operations.SetProperty lens;
    lens.solid = lensMade.solid; lens.name = "Name"; lens.value = "Rear light lens";
    let List<Solid> parts = [housing.solid, lens.solid];
  }
}
