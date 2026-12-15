// expected volume: 39396.2 mm3
// The start of the manufacturability eval: an 80 x 50 x 10 mm plate whose two holes for M6 bolts are 6.2 mm, a size between the
// ISO 273 clearance series (fine 6.4, medium 6.6), so the shop needs a special drill and the bolt barely passes.
// Volume = 80*50*10 - 2*pi*3.1^2*10 = 40000 - 603.8 = 39396.2 mm3. The finding applied (6.6 mm): 40000 - 684.2 = 39315.8 mm3.
MT OddHolePlate {
  descriptor { usage Template; }
  about { summary "Eval start (manufacturability-review): a plate with two M6 bolt holes drilled at a size no clearance series uses."; }
  outputs {
    output Solid solid source steps.boltHoles.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,0.5 m] default 80 mm;
    parameter Length width domain [0.02 m,0.5 m] default 50 mm;
    parameter Length thickness domain [0.003 m,0.05 m] default 10 mm;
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
    module Geometry.Planes.OffsetPlane top;
    top.plane = base.plane; top.distance = inputs.thickness;
    module Geometry.Sketches.Sketch holeCentres;
    holeCentres.plane = top.plane;
    holeCentres.entities = ["point h1 0.03 0", "point h2 -0.03 0", "dim dx O h1 #0", "dim dx h2 O #0", "dim dy O h1 0mm", "dim dy O h2 0mm"];
    holeCentres.dimensions = [inputs.holeSpacing / 2];
    module Geometry.Sketches.SketchPoints holePoints;
    holePoints.plane = holeCentres.plane;
    module Geometry.Hardware.IsoHoleSeries boltHoles;
    boltHoles.solid = plate.solid; boltHoles.at = holePoints.points; boltHoles.size = "M6"; boltHoles.diameter = 6.2 mm;
  }
}
