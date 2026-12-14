MT PP1_10 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.10 (basic sketch and extrusion): a 10 mm upright lug (R20 top, 25 mm hole 45 mm above the origin) standing on two 10 mm flanges that fall 17.5 deg each way from the origin (35 deg between their normals); each flange is a 36 mm wide round-ended lug with a 22 mm hole 32 mm out. Expected volume 46037 mm3."; }
  methodSignature {
    output Solid solid source algorithm.hole.solid;
  }
  configuration { }
  algorithm {
    // Upright lug: front plane (normal -Y), extruded 10 mm. Its sides are square to the flanges and tangent to the R20 top;
    // the construction lines from the arc centre to the tangent points carry the tangency.
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch lug_sketch;
    lug_sketch.plane = plane_xz.plane;
    lug_sketch.entities = [
      "point r1 31.979mm 10.083mm",
      "point rt 19.074mm 51.014mm",
      "point c 0mm 45mm",
      "point lt -19.074mm 51.014mm",
      "point l1 -31.979mm 10.083mm",
      "line bottom_r O r1",
      "line side_r r1 rt",
      "arc top c rt lt",
      "line side_l lt l1",
      "line bottom_l l1 O",
      "axis centre O c",
      "axis radius_r c rt",
      "axis radius_l c lt",
      "vertical centre",
      "dim dy O c #0",
      "dim radius top #1",
      "dim angle bottom_r 17.5",
      "dim angle bottom_l -17.5",
      "perpendicular bottom_r side_r",
      "perpendicular bottom_l side_l",
      "perpendicular radius_r side_r",
      "perpendicular radius_l side_l"
    ];
    lug_sketch.dimensions = [45 mm, 20 mm];
    module Geometry.Solids.ExtrudeClosedProfile lug;
    lug.profile = lug_sketch.profile;
    lug.plane = lug_sketch.plane;
    lug.distance = 10 mm;

    // Right flange: the top plane tilted 17.5 deg about Y, so it holds the flange's underside through the origin.
    // In this sketch u runs along -Y (out from the lug's front face) and v along the flange slope.
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Planes.AnglePlane flange_plane;
    flange_plane.plane = plane_xy.plane;
    flange_plane.axis = "V";
    flange_plane.angle = -17.5 deg;
    module Geometry.Sketches.Sketch flange_sketch;
    flange_sketch.plane = flange_plane.plane;
    flange_sketch.entities = [
      "point f1 0mm 20mm",
      "point f2 32mm 20mm",
      "point f3 32mm 56mm",
      "point f4 0mm 56mm",
      "point fc 32mm 38mm",
      "line g1 f1 f2",
      "arc g2 fc f2 f3",
      "line g3 f3 f4",
      "line g4 f4 f1",
      "circle hole22 fc 11mm",
      "horizontal g1",
      "horizontal g3",
      "vertical g4",
      "vertical f2 f3",
      "vertical f2 fc",
      "vertical O f1",
      "dim dy O f1 #0",
      "dim dy f1 f4 #1",
      "dim dx f1 fc #2",
      "dim radius hole22 #3"
    ];
    flange_sketch.dimensions = [20 mm, 36 mm, 32 mm, 11 mm];
    module Geometry.Solids.ExtrudeClosedProfile flange;
    flange.profile = flange_sketch.profile;
    flange.plane = flange_sketch.plane;
    flange.distance = 10 mm;

    module Geometry.Boolean.BooleanUnion right_half;
    right_half.target = lug.solid;
    right_half.tool = flange.solid;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Operations.MirrorFeature both_flanges;
    both_flanges.feature = right_half.solid;
    both_flanges.plane = plane_yz.plane;

    // The 25 mm hole through the upright lug
    module Geometry.Sketches.Sketch hole_sketch;
    hole_sketch.plane = plane_xz.plane;
    hole_sketch.entities = [
      "point hc 0mm 45mm",
      "circle hole25 hc 12.5mm",
      "vertical O hc",
      "dim dy O hc #0",
      "dim radius hole25 #1"
    ];
    hole_sketch.dimensions = [45 mm, 12.5 mm];
    module Geometry.Operations.ExtrudeCutThroughAll hole;
    hole.solid = both_flanges.solid;
    hole.profile = hole_sketch.profile;
    hole.plane = hole_sketch.plane;
  }
}
