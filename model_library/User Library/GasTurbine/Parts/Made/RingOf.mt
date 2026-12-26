MT RingOf {
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "Copies of one part spread evenly round the machine axis (X), sorted into the ones above and the ones below the split plane. The part is drawn at the top, along +Z. offset is the angle of the first copy from +Y in pitches: 0.5 keeps every copy off the split plane when the count is even. every 3 leaves two of three out, for a lighter view."; useWhen "Use it for the blades, vanes, bolts and burners of the GasTurbine."; }

  outputs {
    output List<Solid> upper source steps.above.copies;      // an odd count puts the middle one above
    output List<Solid> lower source steps.below.copies;
  }

  parameters {
    parameter Solid solid required;
    parameter List<Solid> also default [];                     // more parts drawn with it, copied along
    parameter Integer count domain [2,480] default 12;
    parameter Real offset domain [0,1] default 0.5;
    parameter Integer every domain [1,10] default 1;
  }

  steps {
    module Geometry.Points.PointXYZ centreA;
    module Geometry.Points.PointXYZ centreB(x: 1 m);
    module Geometry.Curves.TwoPointLine axis(startPoint: centreA.point, endPoint: centreB.point);
    // how many stand above the split plane, and how many are drawn
    let Integer top = ceil(inputs.count / 2);
    let Angle pitch = 360 deg / inputs.count;
    let Angle step = pitch * inputs.every;
    // a pattern gives the copies after its seed, so each seed stands one step before the first place
    let List<Solid> seedsAbove = [];
    let List<Solid> seedsBelow = [];
    for each one in inputs.also {
      module Geometry.Operations.RotateSolid alsoAbove(solid: one, axis: axis.line, angle: pitch * inputs.offset - 90 deg - step);
      module Geometry.Operations.RotateSolid alsoBelow(solid: one, axis: axis.line, angle: pitch * (inputs.offset + top) - 90 deg - step);
      append alsoAbove.solid to seedsAbove;
      append alsoBelow.solid to seedsBelow;
    }
    module Geometry.Operations.RotateSolid seedAbove(solid: inputs.solid, axis: axis.line, angle: pitch * inputs.offset - 90 deg - step);
    append seedAbove.solid to seedsAbove;
    module Geometry.Assembly.ComponentPattern above(solids: seedsAbove, kind: "round", axis: axis.line, angle: step, count: ceil(top / inputs.every) + 1);
    module Geometry.Operations.RotateSolid seedBelow(solid: inputs.solid, axis: axis.line, angle: pitch * (inputs.offset + top) - 90 deg - step);
    append seedBelow.solid to seedsBelow;
    module Geometry.Assembly.ComponentPattern below(solids: seedsBelow, kind: "round", axis: axis.line, angle: step, count: ceil((inputs.count - top) / inputs.every) + 1);
  }
}
