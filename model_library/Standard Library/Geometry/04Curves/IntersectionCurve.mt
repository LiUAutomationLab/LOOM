MT IntersectionCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The exact line where the skins of two solids meet or cross (Open CASCADE section): the seam a weld runs along where a plate sits on a bar, or the ring where a tube passes through a plate. curve is the longest loop, length is all loops together (the weld length all round) and loops is how many. Either side can be a surface instead: surfaceA in place of solidA, surfaceB in place of solidB. The two must touch or cross."; useWhen "Use it to find the exact line where two solids or surfaces meet or cross, for a line on a single solid use SectionCurve."; }
  outputs {
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  parameters {
    parameter Solid solidA optional;
    parameter Surface surfaceA optional;
    parameter Solid solidB optional;
    parameter Surface surfaceB optional;
  }
  steps {
    operation intersectionCurve;
  }
}
