MT PP1_05 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.5 (basic sketch and extrusion, inch): a flat 0.3 in spanner: an open jaw (0.8 in round end, 0.5 in opening with a V seat) and a ring end (R0.4 with a 0.5 in across-flats hexagon) joined by a 0.4 in wide handle 3.25 in long between the round ends. Expected volume 0.5492 in3 (9000 mm3)."; }
  methodSignature {
    output Solid solid source algorithm.spanner.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";

    // One sketch: the whole outline (origin at the bottom of the jaw's V) with the hexagon as a hole. Sketch numbers are metres.
    module Geometry.Sketches.Sketch outline;
    outline.plane = plane_xy.plane;
    outline.entities = [
      "point c -3.81mm 0mm",
      "point d 96.33764mm 0mm",
      "point p1 -10.16mm 6.35mm",
      "point p2 -3.81mm 6.35mm",
      "point p3 0mm 0mm",
      "point p4 -3.81mm -6.35mm",
      "point p5 -10.16mm -6.35mm",
      "point p6 -10.16mm -7.93115mm",
      "point p7 4.98882mm -5.08mm",
      "point p8 87.53882mm -5.08mm",
      "point p9 87.53882mm 5.08mm",
      "point p10 4.98882mm 5.08mm",
      "point p11 -10.16mm 7.93115mm",
      "coincident O p3",
      "line jaw_top p1 p2",
      "line v_top p2 p3",
      "line v_bottom p3 p4",
      "line jaw_bottom p4 p5",
      "line tip_bottom p5 p6",
      "arc head_bottom c p6 p7",
      "line handle_bottom p7 p8",
      "arc ring d p8 p9",
      "line handle_top p9 p10",
      "arc head_top c p10 p11",
      "line tip_top p11 p1",
      "horizontal jaw_top",
      "horizontal jaw_bottom",
      "vertical tip_bottom",
      "vertical tip_top",
      "horizontal handle_bottom",
      "horizontal handle_top",
      "horizontal c p3",
      "horizontal p3 d",
      "vertical c p2",
      "vertical c p4",
      "dim radius head_bottom #0",
      "dim radius ring #0",
      "dim dx p1 c #1",
      "dim dx p1 p3 #2",
      "dim dy p5 p1 #3",
      "dim dy p7 p10 #2",
      "dim dx p10 p9 #4",
      "point x1 103.66998mm 0mm",
      "point x2 100.00381mm 6.35mm",
      "point x3 92.67146mm 6.35mm",
      "point x4 89.00529mm 0mm",
      "point x5 92.67146mm -6.35mm",
      "point x6 100.00381mm -6.35mm",
      "point y0 96.33764mm 6.35mm",
      "line e1 x1 x2",
      "line e2 x2 x3",
      "line e3 x3 x4",
      "line e4 x4 x5",
      "line e5 x5 x6",
      "line e6 x6 x1",
      "axis hex_x x1 x4",
      "axis hex_y d y0",
      "midpoint d hex_x",
      "horizontal hex_x",
      "vertical hex_y",
      "online y0 e2",
      "symmetric x2 x6 hex_x",
      "symmetric x3 x5 hex_x",
      "symmetric x2 x3 hex_y",
      "equal e1 e2",
      "dim angle e1 e2 60",
      "dim dy x6 x2 #5"
    ];
    outline.dimensions = [0.4 in, 0.25 in, 0.4 in, 0.5 in, 3.25 in, 0.5 in];
    module Geometry.Solids.ExtrudeClosedProfile spanner;
    spanner.profile = outline.profile;
    spanner.plane = outline.plane;
    spanner.distance = 0.3 in;
  }
}
