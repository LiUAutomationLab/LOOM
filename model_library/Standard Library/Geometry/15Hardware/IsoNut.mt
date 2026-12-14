MT IsoNut {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "ISO 4032 hex nut on the start of the line axis, extending along it, with a bore of the thread diameter. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a hole's rim gives one starting on the rim and going into the hole (a nut on a bolt end: its rim); a round face or a straight edge, from the end nearest the click along it."; useWhen "Place an ISO 4032 hex nut on a line axis, for a bolt head use IsoHexBolt."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.fastener.solid;
  }
  configuration {
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Line axis optional;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter String pitch default "coarse";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    module Geometry.Hardware.FastenerPart fastener;
    fastener.part = "nut";
    fastener.size = inputs.size;
    fastener.axis = inputs.axis;
    fastener.axisSolid = inputs.axisSolid;
    fastener.axisAt = inputs.axisAt;
    fastener.material = inputs.material; fastener.colour = inputs.colour;
    fastener.detail = inputs.detail;
    fastener.pitch = inputs.pitch;
  }
}
