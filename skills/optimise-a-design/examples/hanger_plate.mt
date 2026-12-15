// expected volume: 58982.1 mm3
// A model made ready to optimise, before any study runs. The person asked for "the lightest hanger plate that is still stiff enough";
// the Brief says it must be 150 mm long (the frame), at most 65 mm wide (the slot it hangs in) and at least 5 mm thick. So:
//   variables    thickness 5..12 mm and width 40..70 mm: parameters that drive the shape, each domain covering its study range
//                (length is fixed by a must, so not a variable; holeDiameter fits the M8 bolts and is protected)
//   held         the holes sit holeFromEnd in from each end (the point reads length and holeFromEnd), so every design in the range
//                builds with its holes in place: flexed at both ends of each range before the study (draft_flex)
//   material     set (Aluminium 6061), so mass_kg is a mass and not 0
// The study for propose_optimisation (names as the tool results spell them; responses in SI units):
//   variables   thickness low 5 high 12, width low 40 high 70 (mm, the parameters' unit)
//   objectives  mass_kg min; stiffness max, a derived response: width * thickness ** 3 (a plate's bending stiffness grows so)
//   constraints size_y_m <= 0.065: the width must, in metres; the 5 mm must is the low end of thickness
//   then: a Latin hypercube DOE of 20 designs, read the sensitivity, NSGA-II on what matters, the Pareto front to the person
// Volume = 150*50*8 - 2*pi*4.5^2*8 = 60000 - 1017.9 = 58982.1 mm3 (the start design; the study varies it).
MT HangerPlate {
  descriptor { usage Template; }
  about { summary "Skill example (optimise-a-design): a hanger plate whose thickness and width are the study's variables, its holes held to the ends, its material set, so a DOE and an optimiser can vary it."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters {
    parameter Length length domain [0.1 m,0.3 m] default 150 mm;
    parameter Length width domain [0.04 m,0.07 m] default 50 mm;
    parameter Length thickness domain [0.005 m,0.012 m] default 8 mm;
    parameter Length holeFromEnd domain [0.01 m,0.04 m] default 15 mm;
    parameter Length holeDiameter domain [0.004 m,0.02 m] default 9 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = ["rectangle edge centre O #0 #1"];
    plateOutline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile body;
    body.profile = plateOutline.profile;
    body.plane = plateOutline.plane;
    body.distance = inputs.thickness;
    module Geometry.Points.PointXYZ holeAt;
    holeAt.x = inputs.length / 2 - inputs.holeFromEnd; holeAt.y = 0 m; holeAt.z = inputs.thickness;
    module Geometry.Operations.HoleAtPoints hole;
    hole.solid = body.solid; hole.at = [holeAt.point]; hole.diameter = inputs.holeDiameter; hole.depth = 0 m;
    module Geometry.Planes.StandardPlane middle;
    middle.orientation = "YZ";
    module Geometry.Operations.MirrorFeature holes;
    holes.feature = hole.solid; holes.plane = middle.plane;
    module Geometry.Operations.AssignMaterial plate;
    plate.solid = holes.solid; plate.material = "Aluminium 6061";
  }
}
