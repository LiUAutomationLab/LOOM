MT LinearPattern {
  descriptor { version "0.2"; usage Template; }
  about { summary "Linear array: count copies of a solid at a fixed (dx, dy, dz) step, built from TranslateSolid. The first copy is the original position. skip lists copy numbers to leave out (the original is 0 and cannot be skipped, the copies are 1, 2, ... count - 1): skip [2] leaves out the third place."; useWhen "Use it to place copies of a solid in a straight line with a fixed step, for a two-way grid use Rectangular pattern."; }
  outputs {
    value Solid solid source parameters.solid;
    value Length dx source parameters.dx;
    value Length dy source parameters.dy;
    value Length dz source parameters.dz;
    value Integer count source parameters.count;
    value List<Integer> skip source parameters.skip;
    output List<Solid> solids source steps.solids;
  }
  parameters {
    parameter Solid solid required;
    parameter Length dx default 0.1 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
    parameter Integer count domain [1,512] default 4;
    parameter List<Integer> skip default [];
  }
  steps {
    let List<Solid> solids = [];
    for each n in inputs.skip {
      check n >= 1 and n < inputs.count;
    }
    for each i in range(inputs.count) {
      if not contains(inputs.skip, i) {
        module Geometry.Operations.TranslateSolid copy;
        copy.solid = inputs.solid;
        copy.dx = i * inputs.dx; copy.dy = i * inputs.dy; copy.dz = i * inputs.dz;
        append copy.solid to solids;
      }
    }
  }
}
