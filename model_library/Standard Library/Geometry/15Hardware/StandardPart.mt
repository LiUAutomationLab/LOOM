MT StandardPart {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "A standard part from the library besides the ISO fasteners, along an axis line (its start is where the part begins, its direction the way it runs): family dowel pin is an ISO 2338 parallel pin (m6) of diameter size (2, 3, 4, 5, 6, 8, 10, 12 or 16 mm) and one of its standard lengths, with its end chamfers; family ball bearing is an ISO 15 deep groove ball bearing of the 60 or 62 series (size 6000 to 6010, 6200 to 6210), drawn as two rings and the balls (detail envelope: one solid ring); the other families, each with its standard, are retaining rings DIN 471 and 472, parallel keys DIN 6885, O-rings ISO 3601, shaft seals ISO 6194, roller, angular contact and thrust bearings, plain bushes ISO 3547, spring, clevis and split pins (ISO 8752, 2341, 1234), wire thread inserts DIN 8140, screws ISO 10642, 7380, 4026 and 4014, lock nuts DIN 985, flange bolts and nuts DIN 6921 and 6923, studs DIN 939 (the axis starts at the face of the part, the 1.25 d end goes behind it) and washers ISO 7093, 7090 and DIN 127. Threads are drawn plain. grade and coating go on a screw's, nut's or washer's part number. The part carries its Part number, Description and Standard for the bill of materials, and material (Steel by default). axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a hole's rim gives one starting on the rim and going into the hole (a pin into its hole, a bearing into a bore or onto a shaft end); a round face or a straight edge, from the end nearest the click along it. With no axis and no click it stands on the origin along +Z."; useWhen "Place a non-ISO standard part like a dowel pin along an axis, or a screw, nut or washer kind that Fastener part does not have."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter String family domain ["dowel pin", "ball bearing", "shaft retaining ring", "bore retaining ring", "parallel key", "o-ring", "shaft seal", "roller bearing", "angular contact bearing", "thrust ball bearing", "plain bush", "spring pin", "clevis pin", "split pin", "wire thread insert", "countersunk screw", "button head screw", "set screw", "part thread hex bolt", "lock nut", "large washer", "chamfered washer", "spring washer", "flange bolt", "flange nut", "stud", "GOST 7798-70 hex bolt", "GOST 5915-70 hex nut"] default "dowel pin";
    parameter String size default "6";
    parameter Length length default 20 mm;
    parameter Line axis optional;
    parameter String grade domain ["", "4.6", "5.8", "8.8", "10.9", "12.9", "A2-50", "A2-70", "A4-70", "A4-80"] default "";
    parameter String coating default "";
    parameter String detail domain ["balls", "envelope"] default "balls";
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation standardPart;
  }
}
