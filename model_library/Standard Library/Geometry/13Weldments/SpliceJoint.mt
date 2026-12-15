MT SpliceJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A bolted splice of two I beams or two channels that run on in one line: a plate on each flange (one row of bolts in a channel) and one on each side of the web, all drilled together with the beams, with bolts, washers and nuts. Sizes left at 0 come from the section and the bolt: the flange plates are as thick as the flange. Beams out of line, of another section or with bolts that do not fit are refused with the numbers. The strength is not checked."; useWhen "Use it where a long beam is made of two lengths bolted on site."; }
  outputs {
    output Solid member;
    output Solid other;
    output List<Solid> plates;
    output List<Solid> parts;
    output Integer count;
  }
  parameters {
    parameter Solid member required;
    parameter Solid other required;
    parameter String plates domain ["flanges and web", "flanges", "web"] default "flanges and web";
    parameter Length flangePlate domain [0 m,0.1 m] default 0 mm;
    parameter Integer flangeBolts domain [1,10] default 2;
    parameter Length gauge domain [0 m,1 m] default 0 mm;
    parameter Length webPlate domain [0 m,0.1 m] default 0 mm;
    parameter Integer webBolts domain [1,10] default 1;
    parameter Integer webRows domain [1,10] default 2;
    parameter Length pitch domain [0 m,0.5 m] default 0 mm;
    parameter String bolt domain ["M8", "M10", "M12", "M16", "M20"] default "M12";
    parameter String grade domain ["4.6", "5.8", "8.8", "10.9", "A2-70", "A4-80"] default "8.8";
    parameter String material default "";
  }
  steps {
    operation spliceJoint;
  }
}
