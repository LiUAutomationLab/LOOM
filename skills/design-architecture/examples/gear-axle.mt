// expected volume: 1484888.5 mm3
// Volume = shaft pi*35^2*300 + shoulder pi*(50^2-35^2)*20 + flange pi*(85^2-35^2)*16 - bore pi*6^2*300 - end chamfer pi*137.33 - 8 holes pi*6.5^2*16
//        = 1154535.3 + 80110.6 + 301592.9 - 33929.2 - 431.4 - 16989.7 = 1484888.5 mm3.
// expected box: -85 -60 -85 85 240 85 mm
MT GearAxle {
  descriptor { role Part; usage Template; }
  about { summary "Skill example (design-architecture): one part of a planned product, with everything its list asks for. A wheel axle with its shoulder, a brake flange with eight bolt holes, a grease bore and a lead-in chamfer, drawn at its own origin along Y. axle_d is shared: the assembly gives it, and the wheel and the piston follow it too."; }
  outputs {
    output Solid solid source steps.axle.solid;
  }
  parameters {
    parameter Length axle_d domain [40 mm,90 mm] default 70 mm;
    parameter Length inboard domain [30 mm,200 mm] default 60 mm;
    parameter Length outboard domain [120 mm,400 mm] default 240 mm;
    parameter Length bolt_circle domain [120 mm,150 mm] default 140 mm;
  }
  steps {
    // Half section along Y: grease bore below, shoulder, brake flange and the lead-in chamfer above
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch halfSection;
    halfSection.plane = side.plane;
    halfSection.entities = [
      "point c0 -60mm 0", "point c1 240mm 0", "axis centre c0 c1",
      "point a -60mm 6mm", "point b 240mm 6mm", "point c 240mm 33mm", "point d 238mm 35mm", "point e 76mm 35mm", "point f 76mm 85mm",
      "point g 60mm 85mm", "point h 60mm 50mm", "point i 40mm 50mm", "point j 40mm 35mm", "point k -60mm 35mm",
      "line bore a b", "line end b c", "line lead c d", "line seat d e", "line flangeOut e f", "line flangeRim f g", "line flangeIn g h",
      "line shoulderRim h i", "line shoulderIn i j", "line shank j k", "line back k a",
      "horizontal centre", "horizontal bore", "vertical end", "horizontal seat", "vertical flangeOut", "horizontal flangeRim", "vertical flangeIn",
      "horizontal shoulderRim", "vertical shoulderIn", "horizontal shank", "vertical back",
      "dim dy O c0 0mm", "dim dx c0 O #0", "dim dx O c1 #1", "dim dx a O #0", "dim dx O b #1", "dim dy c0 a 6mm",
      "dim dy c0 k #2", "dim dy c0 d #2", "dim dx c d -2mm", "dim dy c d 2mm",
      "dim dx O i 40mm", "dim dx O h 60mm", "dim dy c0 h 50mm", "dim dx O f 76mm", "dim dy c0 f 85mm"
    ];
    halfSection.dimensions = [inputs.inboard, inputs.outboard, inputs.axle_d / 2];
    module Geometry.Solids.RevolveProfile turned;
    turned.profile = halfSection.profile; turned.axis = halfSection.axis;

    // Eight brake bolts through the flange: one hole, then a ring of them
    module Geometry.Planes.StandardPlane across;
    across.orientation = "XZ";
    module Geometry.Planes.OffsetPlane flangeFace;
    flangeFace.plane = across.plane; flangeFace.distance = -76 mm;
    module Geometry.Sketches.Sketch boltHole;
    boltHole.plane = flangeFace.plane;
    boltHole.entities = ["point p 0 70mm", "circle hole p 6.5mm", "dim dx O p 0mm", "dim dy O p #0"];
    boltHole.dimensions = [inputs.bolt_circle / 2];
    module Geometry.Operations.ExtrudeCut firstBolt;
    firstBolt.solid = turned.solid; firstBolt.profile = boltHole.profile; firstBolt.plane = boltHole.plane; firstBolt.distance = 16 mm;
    module Geometry.Operations.CircularFeaturePattern axle;
    axle.feature = firstBolt.solid; axle.axis = halfSection.axis; axle.count = 8;
  }
}
