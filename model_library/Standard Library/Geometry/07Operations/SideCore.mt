MT SideCore {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A side core (slider) for a hole in the side of a moulded part. Click the outside face the hole goes into, close to the hole: the steel in the hole and margin round it comes out of the mould half as a part of its own, which slides out along the hole. axis gives the direction when the hole is not square to its face. Refused when the part stands in the way of the slide. No slide, spring or angle pin is made."; useWhen "Use it after Shut-offs, on the half that holds the steel in the side hole."; }
  outputs {
    output Solid half;
    output Solid slider;
  }
  parameters {
    parameter Solid half required;
    parameter Solid part required;
    parameter List<Point> at required;
    parameter Length margin domain [0 m,1 m] default 5 mm;
    parameter Line axis optional;
  }
  steps {
    operation sideCore;
  }
}
