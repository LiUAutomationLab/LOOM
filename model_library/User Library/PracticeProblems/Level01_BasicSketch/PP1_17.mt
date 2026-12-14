MT PP1_17 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.17 (basic sketch and extrusion): a 10 mm thick bent link, a 24 mm wide arm rising at 50 degrees from an R12 round end to a 24 mm horizontal bar, 135 mm long and 65 mm high overall, with two 11 mm holes. Expected volume 38693 mm3."; }
  methodSignature {
    output Solid solid source algorithm.link.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch link_sketch;
    link_sketch.plane = plane_xy.plane;
    link_sketch.entities = [
      "point c 0mm 0mm",
      "point t1 -9.192533mm 7.713451mm",
      "point t2 9.192533mm -7.713451mm",
      "point p3 50.067972mm 41mm",
      "point p4 135mm 41mm",
      "point p5 135mm 65mm",
      "point p6 38.876589mm 65mm",
      "arc a1 c t1 t2",
      "line l2 t2 p3",
      "line l3 p3 p4",
      "line l4 p4 p5",
      "line l5 p5 p6",
      "line l6 p6 t1",
      "horizontal l3",
      "vertical l4",
      "horizontal l5",
      "parallel l2 l6",
      "coincident O c",
      "dim radius a1 #0",
      "dim dx c p5 #1",
      "dim dy c p5 #2",
      "dim dy p4 p5 #3",
      "dim angle l2 50",
      "point h1 0mm 0mm",
      "circle hole1 h1 5.5mm",
      "point h2 100mm 53mm",
      "circle hole2 h2 5.5mm",
      "coincident c h1",
      "dim dx h2 p5 #4",
      "dim dy h2 p5 #5"
    ];
    link_sketch.dimensions = [
      12 mm,
      135 mm,
      65 mm,
      24 mm,
      35 mm,
      12 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile link;
    link.profile = link_sketch.profile;
    link.plane = link_sketch.plane;
    link.distance = 10 mm;
  }
}
