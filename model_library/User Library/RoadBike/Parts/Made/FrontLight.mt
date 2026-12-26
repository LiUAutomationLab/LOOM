MT FrontLight {
  // A part of the RoadBike: drawn in the Handlebar's frame, moved sideways to its own middle: the bar's centre line on y through the origin, z up the
  // steering axis, x forward.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A battery front light on the handlebar's 31.8 mm clamp section, beside the stem: a moulded clamp ring and lamp housing in one, with a clear lens (the white front reflector is behind it) set into the front. The beam is level on the bike whatever the head angle. Bodies, in order: housing with its clamp, lens."; }

  outputs {
    output List<Solid> solids source steps.parts;
  }

  parameters {
    parameter Angle headAngle domain [69 deg,75 deg] default 73 deg;
  }

  steps {
    // the level forward direction, seen from the bar's tilted frame
    let Real fx = sin(inputs.headAngle);
    let Real fz = 0 - cos(inputs.headAngle);
    let Length lampZ = 0.033 m;            // the lamp's centre line passes this far above the bar's centre

    // ---- clamp ring round the bar, and the lamp lying on it
    module Geometry.Solids.HollowTube ring;
    ring.x1 = 0 m; ring.y1 = -0.007 m; ring.z1 = 0 m;
    ring.x2 = 0 m; ring.y2 = 0.007 m; ring.z2 = 0 m;
    ring.radius = 0.0199 m; ring.wall = 0.004 m;
    module Geometry.Points.PointXYZ lampBack;
    lampBack.x = 0 m - 0.022 m * fx; lampBack.y = 0 m; lampBack.z = lampZ - 0.022 m * fz;
    module Geometry.Solids.CylinderAt lamp;
    lamp.base = lampBack.point; lamp.direction = "vector"; lamp.dx = fx; lamp.dy = 0; lamp.dz = fz;
    lamp.height = 0.06 m; lamp.radius = 0.014 m;
    module Geometry.Boolean.BooleanUnion moulded;
    moulded.target = ring.solid; moulded.tool = lamp.solid;

    // ---- the lens: 24 mm across, 3 mm thick, 2 mm of it in a recess in the lamp's front
    module Geometry.Points.PointXYZ lensBack;
    lensBack.x = 0.036 m * fx; lensBack.y = 0 m; lensBack.z = lampZ + 0.036 m * fz;
    module Geometry.Solids.CylinderAt lensBlank;
    lensBlank.base = lensBack.point; lensBlank.direction = "vector"; lensBlank.dx = fx; lensBlank.dy = 0; lensBlank.dz = fz;
    lensBlank.height = 0.003 m; lensBlank.radius = 0.012 m;
    module Geometry.Boolean.BooleanDifference recessed;
    recessed.target = moulded.solid; recessed.tool = lensBlank.solid;

    module Geometry.Operations.AssignMaterial housingMade;
    housingMade.solid = recessed.solid; housingMade.material = "ABS Plastic"; housingMade.colour = "#1b1c1e";
    module Geometry.Operations.SetProperty housing;
    housing.solid = housingMade.solid; housing.name = "Name"; housing.value = "Front light";
    module Geometry.Operations.AssignMaterial lensMade;
    lensMade.solid = lensBlank.solid; lensMade.material = "Polycarbonate"; lensMade.colour = "#eef3f6";
    module Geometry.Operations.SetProperty lens;
    lens.solid = lensMade.solid; lens.name = "Name"; lens.value = "Front light lens";
    let List<Solid> parts = [housing.solid, lens.solid];
  }
}
