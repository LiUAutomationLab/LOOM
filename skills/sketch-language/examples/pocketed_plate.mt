// expected volume: 32800 mm3
// A plate 100 x 50 x 8 mm on the XY plane with a 60 x 30 mm pocket 4 mm deep cut into its top face, drawn with dimensions and rules.
// Volume = 100*50*8 - 60*30*4 = 40000 - 7200 = 32800 mm3. The cut is drawn on the top face (z = 8 mm) and goes down, so its distance is negative.
MT PocketedPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (sketch-language): a plate with a pocket, using dimensions, rules, an offset plane and ExtrudeCut."; }
  methodSignature {
    output Solid solid source algorithm.pocket.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plate_outline;
    plate_outline.plane = top.plane;
    plate_outline.entities = [
      "point a 0 0",
      "point b 0.1 0",
      "point c 0.1 0.05",
      "point d 0 0.05",
      "line l1 a b",
      "line l2 b c",
      "line l3 c d",
      "line l4 d a",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "coincident O a",
      "dim dx a b #0",
      "dim dy b c #1"
    ];
    plate_outline.dimensions = [
      100 mm,
      50 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_outline.profile;
    plate.plane = plate_outline.plane;
    plate.distance = 8 mm;
    module Geometry.Planes.OffsetPlane top_face;
    top_face.plane = top.plane;
    top_face.distance = 8 mm;
    module Geometry.Sketches.Sketch pocket_outline;
    pocket_outline.plane = top_face.plane;
    pocket_outline.entities = ["point a 0.02 0.01", "point b 0.08 0.01", "point c 0.08 0.04", "point d 0.02 0.04",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a"];
    module Geometry.Operations.ExtrudeCut pocket;
    pocket.solid = plate.solid;
    pocket.profile = pocket_outline.profile;
    pocket.plane = pocket_outline.plane;
    pocket.distance = -4 mm;
  }
}
