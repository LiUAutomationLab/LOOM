MT HoleThroughParts {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "One hole drilled through several parts of an assembly where they stand: click the face the drill goes in (at, more clicks for more holes) and give the parts. Each part gets its own hole on the same axis: the first one first (simple, counterbore or countersink), the ones between a clearance hole of size and fit, the last one a clearance hole or, with last tapped, the tap drill with its thread noted, depth deep (0 goes through). The parts come back in the same order as parts. The holes are made in this assembly: the part files stay as they are, and each part says so in its property Machined in assembly."; useWhen "Use it to drill a set of parts together so their holes line up; use HoleWizard for a hole in one part, FastenersInHoles to put the screws in."; }
  outputs {
    output List<Solid> parts;
    output Integer count;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter List<Point> at required;
    parameter String size domain specNames("hole_sizes") default "M6";
    parameter String fit domain ["normal", "close"] default "normal";
    parameter String first domain ["simple", "counterbore", "countersink"] default "simple";
    parameter String last domain ["clearance", "tapped"] default "clearance";
    parameter Length depth domain [0 m,10 m] default 0 m;
  }
  steps {
    operation holeThroughParts;
  }
}
