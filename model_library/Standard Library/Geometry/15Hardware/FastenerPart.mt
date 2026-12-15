MT FastenerPart {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Native ISO metric fastener along the line axis (the thread is recorded in the Thread property; detail modeled draws the real helical thread on screws, bolts and nuts, pitch coarse, fine or a pitch in mm). part screw is the socket head cap screw (ISO 4762), bolt the hex bolt (ISO 4017), nut the hex nut (ISO 4032), washer the plain washer (ISO 7089). A screw or bolt has its head bearing on the start of the axis and its shank running length along it (use a standard length: 6, 8, 10, 12, 16, 20, 25 ... mm); a nut or washer sits on the start and extends along the axis. The stack-* parts place the four parts of a bolted joint for a clamped stack of grip starting at the axis start: washers on both faces, a bolt of the shortest standard length that clears the nut, the nut behind its washer; with clamped (the parts the bolt goes through) the grip is measured from those parts round the axis instead of typed. A length that is not a standard one is drawn, but gets no standard part number. Each part carries Part number, Description and Standard properties and a material, so the bill of materials lists it. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a hole's rim gives one starting on the rim and going into the hole (a screw into its hole); a round face or a straight edge, from the end nearest the click along it. With no axis and no click it stands on the origin along +Z."; useWhen "Use it to place a single ISO metric fastener along a specific line axis, choosing the part type and size."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter String part domain ["screw", "bolt", "nut", "washer", "stack-screw", "stack-bolt", "stack-washer-top", "stack-washer-bottom", "stack-nut"] default "screw";
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Length length domain [0 m,1 m] default 0.02 m;
    parameter Length grip domain [0 m,1 m] default 0 m;
    parameter Line axis optional;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter String grade domain ["", "4.6", "5.8", "8.8", "10.9", "12.9", "A2-50", "A2-70", "A4-70", "A4-80"] default "";
    parameter String coating default "";
    parameter String pitch default "coarse";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter List<Solid> clamped default [];
    parameter Real pastNut domain [0,10] default 2;
  }
  steps {
    operation fastenerPart;
  }
}
