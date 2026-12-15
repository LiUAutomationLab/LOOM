MT AssemblyCut {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A cut made after the parts are together: the parts chosen (solids), with a closed sketch or other bodies taken out of each where they stand. With profile and plane (both of the same sketch) it cuts depth deep along the plane's normal, flip the other way, depth 0 right through both ways; or tools are bodies to take away. The cut stays in this assembly: the part files keep their shape, and each part that was cut says so in its property Machined in assembly. A part the cut misses comes back as it was. The parts come back in the same order as parts."; useWhen "Use it for machining after joining: a face milled over two plates, a slot across a weldment, a bore finished in place. For a cut in one part use ExtrudeCut in the part."; }
  outputs {
    value ClosedProfile profile source parameters.profile optional;
    value Plane plane source parameters.plane optional;
    output List<Solid> parts;
    output Integer count;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter ClosedProfile profile optional;
    parameter Plane plane optional;
    parameter Length depth domain [0 m,1000 m] default 0 m;
    parameter Boolean flip default false;
    parameter List<Solid> tools default [];
  }
  steps {
    operation assemblyCut;
  }
}
