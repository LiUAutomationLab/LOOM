MT MateInside {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A mate between a part inside a sub-assembly and a part outside it. The part moves as far as its own mates in the sub-assembly allow, until the face meets; the rest of the sub-assembly stays, and so do other places that use it. Its start goes to the sub-assembly's input for the mate that holds the part. A part that cannot reach is refused."; useWhen "Use it when a flexible sub-assembly, a hinged arm or a sliding rod, must reach a part of the assembly around it."; }
  outputs {
    output List<Real> start;
  }
  parameters {
    parameter Solid part required;
    parameter String face required;
    parameter Point near optional;
    parameter Solid onto required;
    parameter String ontoFace required;
    parameter Point ontoNear optional;
    parameter String kind domain ["coincident", "concentric", "parallel"] default "coincident";
    parameter Boolean flip default false;
    parameter Boolean check default false;
    parameter Solid drawn optional;
    parameter String label default "";
  }
  steps {
    operation mateInside;
  }
}
