// expected volume: 19628.4 mm3
// A 60 x 40 x 10 mm steel plate: a 22 H7 bore for the outer ring of a 608 bearing at the centre, and two 6 H7 dowel holes 40 mm apart.
// Reamed holes are built at the middle of their band: 22 H7 is +0/+21 um (22.0105 mm), 6 H7 is +0/+12 um (6.006 mm).
// 24000 - pi x 11.00525^2 x 10 - 2 x pi x 3.003^2 x 10 = 19628.4 mm3. Every other size is general tolerance ISO 2768-m.
MT HousingPlate {
  descriptor { usage Template; }
  about { summary "Skill example (tolerances-and-fits): sizes at nominal, the fitted holes made with the hole fit H7 (bearing bore, dowel holes), the general tolerance and the dowel fit carried as part properties."; }
  outputs {
    output Solid solid source steps.toleranceNote.solid;
  }
  parameters {
    parameter Length length domain [0.03 m,0.5 m] default 60 mm;
    parameter Length width domain [0.02 m,0.5 m] default 40 mm;
    parameter Length thickness domain [0.003 m,0.1 m] default 10 mm;
    parameter Length bearingBore domain [0.003 m,0.2 m] default 22 mm;
    parameter Length dowelSpacing domain [0.01 m,0.5 m] default 40 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane base;
    base.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = base.plane;
    outline.entities = ["rectangle edge centre O #0 #1"];
    outline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile; plate.plane = outline.plane; plate.distance = inputs.thickness;

    // The bearing bore: a housing for a stationary outer ring is H7, reamed (the hole table and G-code carry the ream)
    module Geometry.Hardware.HoleWizard bore;
    bore.solid = plate.solid; bore.at = Pick(0 mm, 0 mm, 10 mm, 0, 0, 1); bore.diameter = inputs.bearingBore; bore.fit = "H7";

    // Two dowel holes for 6 m6 pins (ISO 2338), H7 reamed, on the long centre line
    module Geometry.Planes.OffsetPlane top;
    top.plane = base.plane; top.distance = inputs.thickness;
    module Geometry.Sketches.Sketch dowelCentres;
    dowelCentres.plane = top.plane;
    dowelCentres.entities = ["point d1 0.02 0", "point d2 -0.02 0", "dim dx O d1 #0", "dim dx d2 O #0", "dim dy O d1 0mm", "dim dy O d2 0mm"];
    dowelCentres.dimensions = [inputs.dowelSpacing / 2];
    module Geometry.Sketches.SketchPoints dowelPoints;
    dowelPoints.plane = dowelCentres.plane;
    module Geometry.Hardware.IsoHoleSeries dowels;
    dowels.solid = bore.solid; dowels.at = dowelPoints.points; dowels.diameter = 6 mm; dowels.fit = "H7";

    module Geometry.Operations.AssignMaterial steel;
    steel.solid = dowels.solid; steel.material = "Steel";
    module Geometry.Operations.SetProperty toleranceNote;
    toleranceNote.solid = steel.solid; toleranceNote.name = "Tolerances"; toleranceNote.value = "ISO 2768-m; dowels 6 m6 in 6 H7; bearing 608 outer ring in 22 H7";
  }
}
