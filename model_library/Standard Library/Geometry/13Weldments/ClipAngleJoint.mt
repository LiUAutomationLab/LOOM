MT ClipAngleJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Two clip angles that bolt the web of an I beam or a channel to a column or another beam: click the end of the beam and the part it meets. The beam is cut back by the gap, an angle goes on each side of the web, and beam, angles and support are drilled and bolted together. The long leg is on the web. A leg too short for the bolt, or angles longer than the web is high, are refused with the numbers. The strength is not checked."; useWhen "Use it for a beam that only has to be held up, not held stiff."; }
  outputs {
    output Solid member;
    output Solid support;
    output List<Solid> plates;
    output List<Solid> parts;
    output Integer count;
  }
  parameters {
    parameter Solid member required;
    parameter Point endAt required;
    parameter Solid support required;
    parameter String angle domain specNames("frame_profiles") default "L 80x80x8";
    parameter Integer rows domain [1,10] default 2;
    parameter Length pitch domain [0 m,0.5 m] default 0 mm;
    parameter Length gap domain [0 m,0.1 m] default 10 mm;
    parameter String bolt domain ["M8", "M10", "M12", "M16", "M20"] default "M16";
    parameter String grade domain ["4.6", "5.8", "8.8", "10.9", "A2-70", "A4-80"] default "8.8";
    parameter String material default "";
  }
  steps {
    operation clipAngleJoint;
  }
}
