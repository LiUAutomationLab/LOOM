// expected volume: 81647.5 mm3
// expected box: -50 -30 0 50 30 34 mm
// A base and a lid that must line up: one LAYOUT sketch holds what they share (the 100 x 60 footprint with R8 corners and the four
// 6 mm bolt holes on an 84 x 44 pattern), and both parts are extruded from it, the base 10 mm on XY and the lid 4 mm starting 30 mm up
// (startOffset). Change the footprint or the hole pattern once and both parts follow, still lined up; neither part is dimensioned from the other.
// Area = 100*60 - 4*(8^2 - pi*8^2/4) - 4*pi*3^2 = 6000 - 54.94 - 113.10 = 5831.96 mm2; volume = 5831.96 * (10 + 4) = 81647.5 mm3.
MT LayoutBaseAndLid {
  descriptor { usage Template; }
  about { summary "Skill example (sketching): one layout sketch driving two parts, a base and a lid, so their holes line up."; }
  outputs {
    output Solid base source steps.base.solid;
    output Solid lid source steps.lid.solid;
  }
  parameters {
    parameter Length length domain [0.03 m,1 m] default 100 mm;
    parameter Length width domain [0.03 m,1 m] default 60 mm;
    parameter Length corner domain [0.001 m,0.02 m] default 8 mm;
    parameter Length pitchX domain [0.01 m,1 m] default 84 mm;
    parameter Length pitchY domain [0.01 m,1 m] default 44 mm;
    parameter Length holeDiameter domain [0.002 m,0.02 m] default 6 mm;
    parameter Length baseThickness domain [0.002 m,0.1 m] default 10 mm;
    parameter Length lidHeight domain [0.005 m,0.5 m] default 30 mm;
    parameter Length lidThickness domain [0.001 m,0.05 m] default 4 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane datum;
    datum.orientation = "XY";
    // The layout: the shared footprint and bolt pattern, centred on the origin
    module Geometry.Sketches.Sketch layout;
    layout.plane = datum.plane;
    layout.entities = [
      "rectangle r centre O #0 #1",
      "fillet f1 r.p1 #2", "fillet f2 r.p2 #2", "fillet f3 r.p3 #2", "fillet f4 r.p4 #2",
      "point h1 -42mm -22mm", "point h2 42mm -22mm", "point h3 42mm 22mm", "point h4 -42mm 22mm",
      "symmetric h1 h2 V", "symmetric h4 h3 V", "symmetric h1 h4 H", "dim dx h1 h2 #3", "dim dy h1 h4 #4",
      "circle c1 h1 3mm", "circle c2 h2 3mm", "circle c3 h3 3mm", "circle c4 h4 3mm",
      "dim diameter c1 #5", "equal c1 c2", "equal c1 c3", "equal c1 c4"
    ];
    layout.dimensions = [inputs.length, inputs.width, inputs.corner, inputs.pitchX, inputs.pitchY, inputs.holeDiameter];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = layout.profile;
    base.plane = layout.plane;
    base.distance = inputs.baseThickness;
    module Geometry.Solids.ExtrudeClosedProfile lid;
    lid.profile = layout.profile;
    lid.plane = layout.plane;
    lid.startOffset = inputs.lidHeight;
    lid.distance = inputs.lidThickness;
  }
}
