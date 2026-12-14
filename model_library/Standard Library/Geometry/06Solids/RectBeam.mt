MT RectBeam {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native rectangular beam of constant section along an oriented straight axis, for frames and weldments. Wall 0 makes a solid bar; a positive wall makes a hollow rectangular tube (the wall must be smaller than half of the width and of the height). The section height lies along world Z, or along X when the beam itself is vertical. Join several beams with BooleanUnion to form a welded frame. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it); a beam along an edge of a part clicked, for example."; useWhen "Use it to create a straight rectangular beam with a constant section, for frames or weldments."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Line axis optional;
    parameter Length width domain [0.0005 m,10 m] default 0.04 m;
    parameter Length height domain [0.0005 m,10 m] default 0.04 m;
    parameter Length wall domain [0 m,5 m] default 0.003 m;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation rectBeam;
  }
}
