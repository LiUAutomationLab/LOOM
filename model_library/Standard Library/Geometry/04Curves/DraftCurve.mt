MT DraftCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The line on a body or a surface where the skin leans by angle to the way the mould opens (dx, dy, dz, up by default). At 0 it is the widest outline seen along the pull: the parting line of a mould. At the draft angle it is the line below which the part needs more draft. Where faces meet at an edge with enough lean on one side only, the line runs along that edge. curve is the longest line, length is all of them together and loops how many."; useWhen "Use it to find the parting line of a curved part, or where its draft runs out; then PartingSurface for the mould and DraftWall for the part. To tilt flat faces use DraftFaces."; }
  outputs {
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  parameters {
    parameter Solid solid optional;
    parameter Surface surface optional;
    parameter Angle angle domain [-89 deg,89 deg] default 0 deg;
    parameter Real dx default 0;
    parameter Real dy default 0;
    parameter Real dz default 1;
  }
  steps {
    operation draftCurve;
  }
}
