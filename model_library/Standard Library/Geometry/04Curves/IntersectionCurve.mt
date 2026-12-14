MT IntersectionCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The exact line where the skins of two solids meet or cross (Open CASCADE section): the seam a weld runs along where a plate sits on a bar, or the ring where a tube passes through a plate. curve is the longest loop, length is all loops together (the weld length all round) and loops is how many. The two solids must touch or cross."; useWhen "Use it to find the exact line where two solids meet or cross, for a line on a single solid use SectionCurve."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  configuration {
    parameter Solid solidA required;
    parameter Solid solidB required;
  }
  algorithm {
    operation intersectionCurve;
  }
}
