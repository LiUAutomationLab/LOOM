MT IsoThreadedRod {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A threaded rod along an axis line (ISO metric, Unified inch or pipe), from the line's start for length. size is M1.6 to M64; pitch is coarse, fine or a pitch in mm that ISO 261 lists for the size (for example 1.25 for M10); tolerance is the tolerance class (6g, 6h, 6e); hand is right or left. detail cosmetic makes a plain rod at the thread's minor diameter and records the thread in the part's Thread property; detail modeled sweeps the real helical thread (slower, a heavier model). The designation, such as M10x1.25-6g, goes in the bill of materials. Inch and pipe threads work too: size 1/4 or #10 (Unified, pitch coarse is UNC and fine is UNF, classes 2A 3A 1A external and 2B 3B 1B internal), G1/4 (BSP parallel, 55 degrees), R1/4 (BSP taper) or NPT1/4 (taper 1:16, drawn as a cosmetic cone). form trapezoidal (ISO 2904: size Tr20 or 20, pitch coarse = the ISO pitch or a pitch in mm), acme (ASME B1.5: an inch size such as 1/2) or buttress (DIN 513: S20) makes a power-screw thread instead of the standard V; starts above 1 makes a multi-start thread whose lead is starts x pitch (Tr20x8(P4)). chamfer is the 45 degree lead-in at the ends of a modeled thread: both, start, end or none. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a hole's rim gives one starting on the rim and going into the hole (a stud in its hole); a round face or a straight edge, from the end nearest the click along it. With no axis and no click it stands on the origin along +Z."; useWhen "Place a standalone threaded rod along an axis line, without a head or nut, for a stud or anchor."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Line axis optional;
    parameter String size default "M10";
    parameter String pitch default "coarse";
    parameter Length length domain [0.001 m,10 m] default 0.05 m;
    parameter String tolerance domain ["6g", "6h", "6e", "2A", "3A", "1A", "A", "B", "std"] default "6g";
    parameter String hand domain ["right", "left"] default "right";
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String form domain ["standard", "trapezoidal", "acme", "buttress"] default "standard";
    parameter Integer starts domain [1,8] default 1;
    parameter String chamfer domain ["both", "start", "end", "none"] default "both";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation threadedRod;
  }
}
