// expected volume: 37947.6 mm3
// The supplier's L-bracket (evals/l_bracket.step, read by ImportStep) rebuilt as MT features, because its sizes were to become
// parameters. The import was measured first, and those numbers are the "before" the rebuild must match:
//   geometry.mass: box x -30..30, y 0..40, z 0..48 mm, volume 37947.6 mm3, one body
//   part.probe: two 6 mm holes along z at x = -20 and 20 mm, y = 26 mm; (0, 4, 30) solid, (0, 20, 20) empty: the upright is at the back
//   part.topology: base 8 mm thick (z 0..8), upright 8 mm thick (y 0..8)
// Rebuilt the way an engineer reads it: ONE L section on the side plane extruded the full width (centred, as the import is), one hole
// and its mirror. Volume = 60*40*8 + 60*8*40 - 2*pi*3^2*8 = 19200 + 19200 - 452.4 = 37947.6 mm3: the same as the import, with the same
// holes, so the rebuild replaces it without moving anything that mates on it. The import stays in the project as the reference.
MT LBracketRebuilt {
  descriptor { usage Template; }
  about { summary "Skill example (editing-imported-models): an imported STEP L-bracket rebuilt as an L section, an extrude and a mirrored hole, driven by parameters, matching the import's volume and holes."; }
  outputs {
    output Solid solid source steps.holes.solid;
  }
  parameters {
    parameter Length width domain [0.02 m,1 m] default 60 mm;
    parameter Length depth domain [0.02 m,1 m] default 40 mm;
    parameter Length height domain [0.02 m,1 m] default 48 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 8 mm;
    parameter Length holeDiameter domain [0.002 m,0.03 m] default 6 mm;
    parameter Length holeSpacing domain [0.01 m,1 m] default 40 mm;
    parameter Length holeFromBack domain [0.01 m,1 m] default 26 mm;
  }
  steps {
    // Base feature: the L section on the side plane (u = y, v = z), extruded across x, centred
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch section;
    section.plane = side.plane;
    section.entities = [
      "point a 0 0", "point b 0.04 0", "point c 0.04 0.008", "point d 0.008 0.008", "point e 0.008 0.048", "point f 0 0.048",
      "line bottom a b", "line baseFront b c", "line baseTop c d", "line uprightFront d e", "line top e f", "line back f a",
      "coincident O a",
      "horizontal bottom", "horizontal baseTop", "horizontal top", "vertical baseFront", "vertical uprightFront", "vertical back",
      "dim dx a b #0", "dim dy a f #1", "dim dy b c #2", "dim dx f e #2"
    ];
    section.dimensions = [inputs.depth, inputs.height, inputs.thickness];
    module Geometry.Solids.ExtrudeClosedProfile bracket;
    bracket.profile = section.profile;
    bracket.plane = section.plane;
    bracket.distance = inputs.width;
    bracket.startOffset = -inputs.width / 2;

    // The bolt holes: one through the base, mirrored across the middle
    module Geometry.Points.PointXYZ holeAt;
    holeAt.x = inputs.holeSpacing / 2; holeAt.y = inputs.holeFromBack; holeAt.z = inputs.thickness;
    module Geometry.Operations.HoleAtPoints hole;
    hole.solid = bracket.solid; hole.at = [holeAt.point]; hole.diameter = inputs.holeDiameter; hole.depth = 0 m;
    module Geometry.Planes.StandardPlane middle;
    middle.orientation = "YZ";
    module Geometry.Operations.MirrorFeature holes;
    holes.feature = hole.solid; holes.plane = middle.plane;
  }
}
