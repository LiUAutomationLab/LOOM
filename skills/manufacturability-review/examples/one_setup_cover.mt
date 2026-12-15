// expected volume: 33401.6 mm3
// A cover plate after a manufacturability review, 80 x 50 x 10 mm aluminium 6082: every feature is cut from the top face (one
// setup); the pocket's inside corners are R5, which a 10 mm cutter leaves and which is more than a third of the 4 mm depth; the two bolt holes
// are standard M6 clearance holes (6.6 mm, ISO 273 medium) from the hole series, not a typed diameter.
// Volume = 80*50*10 - (50*30 - (4 - pi)*5^2)*4 - 2*pi*3.3^2*10 = 40000 - 5914.2 - 684.2 = 33401.6 mm3.
MT OneSetupCover {
  descriptor { usage Template; }
  about { summary "Skill example (manufacturability-review): a cover plate made from one side in one setup, with a pocket whose corner radius a standard cutter leaves and standard clearance holes."; }
  outputs {
    output Solid solid source steps.aluminium.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,0.5 m] default 80 mm;
    parameter Length width domain [0.03 m,0.5 m] default 50 mm;
    parameter Length thickness domain [0.005 m,0.05 m] default 10 mm;
    parameter Length pocketLength domain [0.01 m,0.4 m] default 50 mm;
    parameter Length pocketWidth domain [0.01 m,0.4 m] default 30 mm;
    parameter Length pocketDepth domain [0.0005 m,0.04 m] default 4 mm;
    parameter Length cornerRadius domain [0.001 m,0.02 m] default 5 mm;
    parameter Length holeSpacing domain [0.01 m,0.4 m] default 60 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane base;
    base.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = base.plane;
    outline.entities = ["rectangle r centre O #0 #1"];
    outline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile; plate.plane = outline.plane; plate.distance = inputs.thickness;

    // One setup, from the top face: the pocket (corner radius = the cutter's), then the holes
    module Geometry.Planes.OffsetPlane top;
    top.plane = base.plane; top.distance = inputs.thickness;
    module Geometry.Sketches.Sketch pocketOutline;
    pocketOutline.plane = top.plane;
    pocketOutline.entities = ["rectangle pk centre O #0 #1", "fillet f1 pk.p1 #2", "fillet f2 pk.p2 #2", "fillet f3 pk.p3 #2", "fillet f4 pk.p4 #2"];
    pocketOutline.dimensions = [inputs.pocketLength, inputs.pocketWidth, inputs.cornerRadius];
    module Geometry.Operations.ExtrudeCut pocket;
    pocket.solid = plate.solid; pocket.profile = pocketOutline.profile; pocket.plane = pocketOutline.plane;
    pocket.distance = inputs.pocketDepth; pocket.flip = true;
    module Geometry.Sketches.Sketch holeCentres;
    holeCentres.plane = top.plane;
    holeCentres.entities = ["point h1 0.03 0", "point h2 -0.03 0", "dim dx O h1 #0", "dim dx h2 O #0", "dim dy O h1 0mm", "dim dy O h2 0mm"];
    holeCentres.dimensions = [inputs.holeSpacing / 2];
    module Geometry.Sketches.SketchPoints holePoints;
    holePoints.plane = holeCentres.plane;
    module Geometry.Hardware.IsoHoleSeries boltHoles;
    boltHoles.solid = pocket.solid; boltHoles.at = holePoints.points; boltHoles.size = "M6";
    module Geometry.Operations.AssignMaterial aluminium;
    aluminium.solid = boltHoles.solid; aluminium.material = "Aluminium 6082";
  }
}
