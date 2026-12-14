MT PP1_14 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.14 (basic sketch and extrusion): a 300 x 175 x 10 base plate with R20 corners and four 20 mm corner holes, and a 10 mm upright blade 120 wide, 75 high overall, R10 top corners and a 25 mm hole 55 up, centred on the plate. Origin at the plate's bottom centre. Expected volume 581662 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    // Base plate on the Top plane: rounded rectangle, the corner holes concentric with the R20 corner arcs.
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch plate_sketch;
    plate_sketch.plane = plane_xy.plane;
    plate_sketch.entities = [
      "point c1 130mm -67.5mm",
      "point c2 130mm 67.5mm",
      "point c3 -130mm 67.5mm",
      "point c4 -130mm -67.5mm",
      "point p1 -130mm -87.5mm",
      "point p2 130mm -87.5mm",
      "point p3 150mm -67.5mm",
      "point p4 150mm 67.5mm",
      "point p5 130mm 87.5mm",
      "point p6 -130mm 87.5mm",
      "point p7 -150mm 67.5mm",
      "point p8 -150mm -67.5mm",
      "line bottom p1 p2",
      "arc a1 c1 p2 p3",
      "line right p3 p4",
      "arc a2 c2 p4 p5",
      "line top p5 p6",
      "arc a3 c3 p6 p7",
      "line left p7 p8",
      "arc a4 c4 p8 p1",
      "horizontal bottom",
      "horizontal top",
      "vertical right",
      "vertical left",
      "circle h1 c1 10mm",
      "circle h2 c2 10mm",
      "circle h3 c3 10mm",
      "circle h4 c4 10mm",
      "dim dx p8 p3 #0",
      "dim dy p1 p6 #1",
      "dim radius a1 #2",
      "dim radius h1 #3"
    ];
    plate_sketch.dimensions = [300 mm, 175 mm, 20 mm, 10 mm];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_sketch.profile;
    plate.plane = plate_sketch.plane;
    plate.distance = 10 mm;
    // Blade on the Right plane (u = Y, v = Z), standing on the plate top, extruded 10 mm symmetric about the mid plane.
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch blade_sketch;
    blade_sketch.plane = plane_yz.plane;
    blade_sketch.entities = [
      "point b1 -60mm 10mm",
      "point b2 60mm 10mm",
      "point b3 60mm 65mm",
      "point k1 50mm 65mm",
      "point b4 50mm 75mm",
      "point b5 -50mm 75mm",
      "point k2 -50mm 65mm",
      "point b6 -60mm 65mm",
      "line base b1 b2",
      "line side1 b2 b3",
      "arc r1 k1 b3 b4",
      "line crest b4 b5",
      "arc r2 k2 b5 b6",
      "line side2 b6 b1",
      "horizontal base",
      "vertical side1",
      "horizontal crest",
      "vertical side2",
      "point hc 0mm 55mm",
      "circle hole hc 12.5mm",
      "dim dx b1 b2 #0",
      "dim dy O b4 #1",
      "dim radius r1 #2",
      "dim dy O hc #3",
      "dim radius hole #4"
    ];
    blade_sketch.dimensions = [120 mm, 75 mm, 10 mm, 55 mm, 12.5 mm];
    module Geometry.Solids.ExtrudeSymmetric blade;
    blade.profile = blade_sketch.profile;
    blade.plane = blade_sketch.plane;
    blade.distance = 10 mm;
    module Geometry.Boolean.BooleanUnion body;
    body.target = plate.solid;
    body.tool = blade.solid;
  }
}
