MT IsoWasher {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "ISO 7089 plain washer on the start of the line axis, extending along it. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a hole's rim gives one starting on the rim and going into the hole (the washer on the hole); a round face or a straight edge, from the end nearest the click along it."; useWhen "Insert a single ISO 7089 plain washer on a line axis, for example under a bolt head in a fastener stack."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.fastener.solid;
  }
  configuration {
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Line axis optional;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    module Geometry.Hardware.FastenerPart fastener;
    fastener.part = "washer";
    fastener.size = inputs.size;
    fastener.axis = inputs.axis;
    fastener.axisSolid = inputs.axisSolid;
    fastener.axisAt = inputs.axisAt;
    fastener.material = inputs.material; fastener.colour = inputs.colour;
  }
}
