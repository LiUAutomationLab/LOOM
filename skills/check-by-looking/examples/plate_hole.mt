// expected volume: 23658.1 mm3
// A 60 x 40 x 10 mm plate with an M6 clearance hole (6.6 mm, ISO 273 medium) through it 20 mm in from the front-left corner:
// 24000 mm3 less pi x 3.3^2 x 10 = 342.1 mm3. Look: view_look side top, view_pick on the hole's rim says the plate, face of the bore.
MT LookCheckPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (check-by-looking): a plate with one hole, to check from the top that the hole is where it was meant and goes through."; }
  methodSignature {
    output Solid solid source algorithm.hole.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = ground.plane;
    outline.entities = ["point a 0mm 0mm", "point b 60mm 0mm", "point c 60mm 40mm", "point d 0mm 40mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a"];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = 10 mm;
    module Geometry.Hardware.HoleWizard hole;
    hole.solid = plate.solid;
    hole.at = Pick(20 mm, 20 mm, 10 mm, 0, 0, 1);
    hole.size = "M6";
  }
}
