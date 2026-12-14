// expected volume: 19083.1 mm3
// Volume = pi*10^2*50 + pi*6^2*30 - (pi*6^2*1 - pi*1*(6^2+6*5+5^2)/3) (end chamfer) = 15708.0 + 3392.9 - 17.8 = 19083.1 mm3 (the cosmetic thread adds none).
MT TurnedShaft {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (turned-part): a stepped shaft turned on a lathe. One half section with its 45 degree end chamfer is sketched on the XY plane with the centre line on X and revolved once; the M12 thread on the small end is a thread feature."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.shaft.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,1 m] default 80 mm;
    parameter Length diameter domain [0.005 m,0.2 m] default 20 mm;
    parameter Length journalDiameter domain [0.003 m,0.2 m] default 12 mm;
    parameter Length journalLength domain [0.005 m,1 m] default 30 mm;
    parameter Length chamfer domain [0.0002 m,0.01 m] default 1 mm;
  }
  algorithm {
    // Half section: centre line on X, the outline above it, the end chamfer drawn in the section
    module Geometry.Planes.StandardPlane side;
    side.orientation = "XY";
    module Geometry.Sketches.Sketch halfSection;
    halfSection.plane = side.plane;
    halfSection.entities = [
      "point a 0 0", "point b 0.08 0", "point c 0.08 0.005", "point d 0.079 0.006", "point e 0.05 0.006", "point f 0.05 0.01", "point g 0 0.01",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g a",
      "axis centre a b",
      "coincident O a", "horizontal l1", "vertical l2", "horizontal l4", "vertical l5", "horizontal l6", "vertical l7",
      "dim dx a b #0", "dim dy a g #1", "dim dy a e #2", "dim dx e b #3", "dim dx d b #4", "dim dy c d #4"
    ];
    halfSection.dimensions = [inputs.length, inputs.diameter / 2, inputs.journalDiameter / 2, inputs.journalLength, inputs.chamfer];
    module Geometry.Solids.RevolveProfile blank;
    blank.profile = halfSection.profile; blank.axis = halfSection.axis;

    // Thread on the journal: a point on its round face names it
    module Geometry.Points.PointXYZ onJournal;
    onJournal.x = inputs.length - inputs.journalLength / 2; onJournal.y = inputs.journalDiameter / 2; onJournal.z = 0 m;
    module Geometry.Hardware.ThreadOnFace shaft;
    shaft.solid = blank.solid; shaft.at = [onJournal.point]; shaft.size = "M12";
  }
}
