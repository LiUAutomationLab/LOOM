MT OffsetSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The surface moved along its normal by a distance at every point (negative: against the normal): the inside of a skin, a coating face, a tool path surface. Curved surfaces grow or shrink with the offset."; useWhen "Use it to create a parallel surface at a constant distance from an existing surface, for example to define a coating face."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Surface surface required;
    parameter Length distance domain [-10 m,10 m] default 5 mm;
  }
  steps {
    operation offsetSurface;
  }
}
