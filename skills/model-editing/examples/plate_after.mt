// expected volume: 31375.9 mm3
// AFTER the edit "Make the plate 2 mm thinner, put the holes 60 mm apart and round its corners to 5 mm" (plate_before.mt was the
// model before). Three changes, each made where the value is decided, nothing patched on top:
//   thickness 10 -> 8 mm         one parameter (draft_set_parameter); the hole point's z reads it, so the holes still start on top
//   holeSpacing 50 -> 60 mm      one parameter; the mirror follows, both holes move
//   corners R5                   a new parameter cornerRadius and four fillet statements IN the plate's sketch (not a fillet step
//                                after, not a new body): the outline is the base feature, so the rounding belongs to it
// Every module name and the output stay as they were, so anything that reads this part (a mate on `holes`, a drawing) still works.
// Volume = (80*50 - 4*(5^2 - pi*5^2/4))*8 - 2*pi*3^2*8 = 31828.3 - 452.4 = 31375.9 mm3 (before 39434.5: down 8058.6, as expected).
MT EditPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (model-editing), after: the same plate 2 mm thinner, holes 60 mm apart, corners rounded in its sketch."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.holes.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,1 m] default 80 mm;
    parameter Length width domain [0.02 m,1 m] default 50 mm;
    parameter Length thickness domain [0.002 m,0.1 m] default 8 mm;
    parameter Length holeSpacing domain [0.01 m,1 m] default 60 mm;
    parameter Length holeDiameter domain [0.002 m,0.05 m] default 6 mm;
    parameter Length cornerRadius domain [0.001 m,0.02 m] default 5 mm;
  }
  algorithm {
    // Base feature: the plate outline, centred on the origin, corners rounded in the sketch, extruded up
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = [
      "rectangle edge centre O #0 #1",
      "fillet f1 edge.p1 #2",
      "fillet f2 edge.p2 #2",
      "fillet f3 edge.p3 #2",
      "fillet f4 edge.p4 #2"
    ];
    plateOutline.dimensions = [inputs.length, inputs.width, inputs.cornerRadius];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plateOutline.profile;
    plate.plane = plateOutline.plane;
    plate.distance = inputs.thickness;

    // Holes: one through hole on the top face, mirrored across YZ
    module Geometry.Points.PointXYZ holeAt;
    holeAt.x = inputs.holeSpacing / 2; holeAt.y = 0 m; holeAt.z = inputs.thickness;
    module Geometry.Operations.HoleAtPoints hole;
    hole.solid = plate.solid; hole.at = [holeAt.point]; hole.diameter = inputs.holeDiameter; hole.depth = 0 m;
    module Geometry.Planes.StandardPlane sideways;
    sideways.orientation = "YZ";
    module Geometry.Operations.MirrorFeature holes;
    holes.feature = hole.solid; holes.plane = sideways.plane;
  }
}
