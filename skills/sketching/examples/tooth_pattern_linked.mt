// expected volume: 6480 mm3
// A comb: a 5 mm thick strip with 10 teeth 4 wide and 6 tall at an 8 mm pitch, 6 mm of strip left at each end. The sizes a designer
// would change are the parameters (the global variables): pitch, count, tooth size, margin. The strip's length is not typed: it is
// worked from them (2*margin + (count-1)*pitch + toothWidth = 88 mm), so changing the count or the pitch keeps the margins. The first
// tooth is placed from the datum O, drawn once and repeated by a sketch pattern whose spacing is the pitch.
// The pattern's count is %0, the first entry of the sketch's counts list, which follows the Integer parameter count: one number
// drives the teeth and the strip length together.
// Volume = 88*12*5 + 10*4*6*5 = 5280 + 1200 = 6480 mm3.
MT LinkedComb {
  descriptor { usage Template; }
  about { summary "Skill example (sketching): a sketch pattern driven by named parameters, a length worked from them."; }
  outputs {
    output Solid solid source steps.teeth.solid;
  }
  parameters {
    parameter Length pitch domain [0.002 m,0.1 m] default 8 mm;
    parameter Length toothWidth domain [0.001 m,0.05 m] default 4 mm;
    parameter Length toothHeight domain [0.001 m,0.05 m] default 6 mm;
    parameter Length margin domain [0.001 m,0.1 m] default 6 mm;
    parameter Length stripHeight domain [0.002 m,0.1 m] default 12 mm;
    parameter Length thickness domain [0.001 m,0.05 m] default 5 mm;
    parameter Integer count domain [2,200] default 10;
  }
  steps {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XY";
    module Geometry.Sketches.Sketch stripSketch;
    stripSketch.plane = front.plane;
    stripSketch.entities = ["rectangle strip O #0 #1"];
    stripSketch.dimensions = [2 * inputs.margin + (inputs.count - 1) * inputs.pitch + inputs.toothWidth, inputs.stripHeight];
    module Geometry.Solids.ExtrudeClosedProfile strip;
    strip.profile = stripSketch.profile;
    strip.plane = stripSketch.plane;
    strip.distance = inputs.thickness;
    module Geometry.Sketches.Sketch toothSketch;
    toothSketch.plane = front.plane;
    toothSketch.entities = [
      "point a 6mm 12mm", "dim dx O a #0", "dim dy O a #1",
      "rectangle t a #2 #3",
      "pattern row linear #4 0mm %0 t.s1 t.s2 t.s3 t.s4"
    ];
    toothSketch.dimensions = [inputs.margin, inputs.stripHeight, inputs.toothWidth, inputs.toothHeight, inputs.pitch];
    toothSketch.counts = [inputs.count];
    module Geometry.Solids.ExtrudeClosedProfile teeth;
    teeth.profile = toothSketch.profile;
    teeth.plane = toothSketch.plane;
    teeth.distance = inputs.thickness;
    teeth.operation = "join";
    teeth.targets = [strip.solid];
  }
}
