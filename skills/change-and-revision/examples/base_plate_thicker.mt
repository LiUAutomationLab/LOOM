// expected volume: 84873.2 mm3
// AFTER the change "Make the base plate 12 mm thick" on a plate others rely on (evals/base_plate.mt was the model before). How the
// change reached the design, and what it touches, is the point of this example, not the edit (that is model-editing):
//   route        a direct edit in the draft: the plate is not released and no value of it is protected or cited (project.rules,
//                evidence.read); /checkpoint "before 12 mm plate" first, because the assembly and the drawing read it
//   the change   one parameter, thickness 10 -> 12 mm; the hole point reads it, so the holes still start on the top face
//   names kept   plateOutline, plate, hole, holes and the output solid: the assembly mates on holes, the drawing dimensions plate and
//                holes, so none is renamed or rebuilt (a /diff shows one parameter changed and nothing removed)
//   downstream   the assembly: the plate grows 2 mm upward from its bottom face, so whatever sits on top moves 2 mm (check /mates and
//                /clash there); the drawing's thickness dimension now reads 12 (a released drawing needs revision B, not an edit);
//                no cited values; no knowledge objects on the plate
// Volume = 120*60*12 - 2*pi*4.5^2*12 = 86400 - 1526.8 = 84873.2 mm3 (before 70727.7: up by exactly 12/10, as a prism should).
MT BasePlateThicker {
  descriptor { usage Template; }
  about { summary "Skill example (change-and-revision), after: the base plate 120 x 60 x 12 mm with two 9 mm bolt holes 80 mm apart. The assembly mates on its holes and its drawing dimensions plate and holes."; }
  outputs {
    output Solid solid source steps.holes.solid;
  }
  parameters {
    parameter Length length domain [0.02 m,1 m] default 120 mm;
    parameter Length width domain [0.02 m,1 m] default 60 mm;
    parameter Length thickness domain [0.002 m,0.1 m] default 12 mm;
    parameter Length holeSpacing domain [0.01 m,1 m] default 80 mm;
    parameter Length holeDiameter domain [0.002 m,0.05 m] default 9 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = ["rectangle edge centre O #0 #1"];
    plateOutline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plateOutline.profile;
    plate.plane = plateOutline.plane;
    plate.distance = inputs.thickness;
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
