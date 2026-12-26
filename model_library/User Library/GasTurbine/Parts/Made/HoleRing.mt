MT HoleRing {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Cutting tools for a ring of round holes along the machine axis: cylinders from x on, on a circle, sorted above and below the split plane. all gives them in one list for a part that is not split."; useWhen "Use it for the bolt holes of discs, shafts and flanges of the GasTurbine."; }
  outputs {
    output List<Solid> upper source steps.ring.upper;
    output List<Solid> lower source steps.ring.lower;
    output List<Solid> all source steps.round.copies;
  }
  parameters {
    parameter Length x default 0 m;
    parameter Length length domain [1 mm,1 m] default 50 mm;
    parameter Length circle domain [10 mm,2 m] default 200 mm;       // radius of the hole circle
    parameter Length diameter domain [1 mm,400 mm] default 30 mm;
    parameter Integer count domain [2,240] default 12;
    parameter Real offset domain [0,1] default 0;
  }
  steps {
    module Geometry.Points.PointXYZ spot(x: inputs.x, z: inputs.circle);
    module Geometry.Solids.CylinderAt hole(base: spot.point, direction: "X", height: inputs.length, radius: inputs.diameter / 2);
    module GasTurbine.Parts.Made.RingOf ring(solid: hole.solid, count: inputs.count, offset: inputs.offset);
    module Geometry.Points.PointXYZ centreA;
    module Geometry.Points.PointXYZ centreB(x: 1 m);
    module Geometry.Curves.TwoPointLine axis(startPoint: centreA.point, endPoint: centreB.point);
    module Geometry.Operations.RotateSolid seed(solid: hole.solid, axis: axis.line, angle: (inputs.offset - 1) * 360 deg / inputs.count - 90 deg);
    module Geometry.Assembly.ComponentPattern round(solids: [seed.solid], kind: "round", axis: axis.line, angle: 360 deg / inputs.count, count: inputs.count + 1);
  }
}
