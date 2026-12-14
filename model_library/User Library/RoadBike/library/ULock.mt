MT ULock {
  // A part of the RoadBike: drawn like the BottleCage, with the lower bottle boss centre on the origin on the tube's surface; +x along the tube
  // toward the upper boss, +z out of the tube. It goes on the seat-tube bosses in place of a second bottle.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A mini U-lock in its frame bracket. Bracket: the bottle-cage strap (115 x 14 x 3 mm, two 5.5 mm slots 64 mm apart for the M5 boss screws) with a cradle block and a clamp ring that hold the crossbar across the tube. Lock: a 28 mm steel crossbar 165 mm long and a 13 mm hardened steel shackle, 99 mm between its legs (85 mm inside) and 150 mm inside length, whose legs straddle the seat tube and run up it. Each body has its own material (solids)."; }

  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.parts;
  }

  configuration { }

  algorithm {
    let List<Solid> parts = [];
    let Length barX = -0.017 m;            // the crossbar lies across the tube below the lower boss, its clamp clear of the screw head
    let Length barZ = 0.023 m;             // its axis: strap 3 mm, cradle 6 mm, crossbar radius 14 mm
    let Length legY = 0.0495 m;            // shackle legs 99 mm apart (85 mm inside, 13 mm rod)

    // ---- bracket: the cage strap, a cradle under the crossbar and a clamp ring round it, one moulded part
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch strapOutline;
    strapOutline.plane = top.plane;
    strapOutline.entities = [
      "point c 37.5mm 0mm", "rectangle strap centre c 115mm 14mm round 6mm",
      "point s1 -2.5mm 0mm", "point s2 2.5mm 0mm", "slot lowerSlot s1 s2 5.5mm",
      "point s3 61.5mm 0mm", "point s4 66.5mm 0mm", "slot upperSlot s3 s4 5.5mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile strap;
    strap.profile = strapOutline.profile; strap.plane = top.plane; strap.distance = 0.003 m;
    module Geometry.Points.PointXYZ cradleCorner;
    cradleCorner.x = barX - 0.003 m; cradleCorner.y = -0.012 m; cradleCorner.z = 0.0025 m;
    module Geometry.Solids.Box cradle;
    cradle.corner = cradleCorner.point; cradle.sizeX = 0.012 m; cradle.sizeY = 0.024 m; cradle.sizeZ = 0.008 m;
    module Geometry.Solids.HollowTube clamp;
    clamp.x1 = barX; clamp.y1 = -0.009 m; clamp.z1 = barZ;
    clamp.x2 = barX; clamp.y2 = 0.009 m; clamp.z2 = barZ;
    clamp.radius = 0.0175 m; clamp.wall = 0.0035 m;
    module Geometry.Boolean.BooleanUnion moulded;
    moulded.target = strap.solid; moulded.tool = cradle.solid; moulded.tools = [clamp.solid];
    module Geometry.Operations.AssignMaterial bracket;
    bracket.solid = moulded.solid; bracket.material = "ABS Plastic"; bracket.colour = "#1b1c1e";
    append bracket.solid to parts;

    // ---- crossbar: the lock body, across the tube
    module Geometry.Points.PointXYZ barA;
    barA.x = barX; barA.y = -0.0825 m; barA.z = barZ;
    module Geometry.Points.PointXYZ barB;
    barB.x = barX; barB.y = 0.0825 m; barB.z = barZ;
    module Geometry.Curves.TwoPointLine barAxis;
    barAxis.startPoint = barA.point; barAxis.endPoint = barB.point;
    module Geometry.Solids.Cylinder barBody;
    barBody.axis = barAxis.line; barBody.radius = 0.014 m;
    module Geometry.Operations.AssignMaterial crossbar;
    crossbar.solid = barBody.solid; crossbar.material = "Steel"; crossbar.colour = "#f2c200";
    append crossbar.solid to parts;

    // ---- shackle: a 13 mm rod bent into a U, its legs into the crossbar either side of the tube, 150 mm inside length
    module Geometry.Points.PointXYZ u1;
    u1.x = barX; u1.y = 0 m - legY; u1.z = barZ;
    module Geometry.Points.PointXYZ u2;
    u2.x = barX + 0.014 m + 0.15 m + 0.0065 m; u2.y = 0 m - legY; u2.z = barZ;
    module Geometry.Points.PointXYZ u3;
    u3.x = barX + 0.014 m + 0.15 m + 0.0065 m; u3.y = legY; u3.z = barZ;
    module Geometry.Points.PointXYZ u4;
    u4.x = barX; u4.y = legY; u4.z = barZ;
    module Geometry.Weldments.BentTube shackleRod;
    shackleRod.points = [u1.point, u2.point, u3.point, u4.point];
    shackleRod.diameter = 0.013 m; shackleRod.wall = 0 m; shackleRod.radius = 0.045 m; shackleRod.material = "Steel";
    append shackleRod.solid to parts;
  }
}
