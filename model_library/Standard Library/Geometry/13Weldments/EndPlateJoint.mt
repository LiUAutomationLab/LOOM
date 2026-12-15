MT EndPlateJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A bolted end plate: click the end of a beam and the part it is bolted to, such as a column. The beam is cut back by the plate, the plate is made and drilled with the part behind it, and the bolts go in with washers and nuts. Where the other part is the end of a beam of the same section, each beam gets a plate. An I beam has its bolts beside the web, extended adds a row past the flange; a tube has them outside. Width, rows and distances left at 0 come from the section and the bolt. Bolts that do not fit, stand too near an edge or run into something are refused or told with the numbers. The strength is not checked."; useWhen "Use it for a beam bolted to a column, or two tubes or beams bolted end to end."; }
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
    parameter String kind domain ["flush", "extended", "extended both ways"] default "flush";
    parameter Length thickness domain [0.003 m,0.1 m] default 12 mm;
    parameter Length width domain [0 m,2 m] default 0 mm;
    parameter Integer rows domain [1,8] default 2;
    parameter Length gauge domain [0 m,2 m] default 0 mm;
    parameter String bolt domain ["M8", "M10", "M12", "M16", "M20"] default "M16";
    parameter String grade domain ["4.6", "5.8", "8.8", "10.9", "A2-70", "A4-80"] default "8.8";
    parameter String material default "";
  }
  steps {
    operation endPlateJoint;
  }
}
