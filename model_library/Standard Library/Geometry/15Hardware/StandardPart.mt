MT StandardPart {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A standard part from the library besides the ISO fasteners, along an axis line (its start is where the part begins, its direction the way it runs): family dowel pin is an ISO 2338 parallel pin (m6) of diameter size (2, 3, 4, 5, 6, 8, 10, 12 or 16 mm) and one of its standard lengths, with its end chamfers; family ball bearing is an ISO 15 deep groove ball bearing of the 60 or 62 series (size 6000 to 6010, 6200 to 6210), as the simplified envelope a CAD library places: bore, outside diameter and width as one ring. The part carries its Part number, Description and Standard for the bill of materials, and material (Steel by default). axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a hole's rim gives one starting on the rim and going into the hole (a pin into its hole, a bearing into a bore or onto a shaft end); a round face or a straight edge, from the end nearest the click along it. With no axis and no click it stands on the origin along +Z."; useWhen "Place a non-ISO standard part like a dowel pin along an axis, when the part is not a bolt, nut, or washer."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter String family domain ["dowel pin", "ball bearing", "GOST 7798-70 hex bolt", "GOST 5915-70 hex nut"] default "dowel pin";
    parameter String size default "6";
    parameter Length length default 20 mm;
    parameter Line axis optional;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation standardPart;
  }
}
