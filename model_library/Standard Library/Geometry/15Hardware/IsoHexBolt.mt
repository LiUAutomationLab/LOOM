MT IsoHexBolt {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "ISO 4017 hex head bolt along the line axis: the head bears on the start of the axis and the shank runs length along it. Pick a standard size and length; the part number, description and standard are recorded for the bill of materials. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a hole's rim gives one starting on the rim and going into the hole (the bolt seated in it); a round face or a straight edge, from the end nearest the click along it."; useWhen "Insert an ISO 4017 hex head bolt along a line axis, choosing this over IsoScrew for a hex head or IsoFastenerStack for a full clamped joint."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.fastener.solid;
  }
  configuration {
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Length length domain [0.006 m,0.2 m] default 0.02 m;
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
    fastener.part = "bolt";
    fastener.size = inputs.size;
    fastener.length = inputs.length;
    fastener.axis = inputs.axis;
    fastener.axisSolid = inputs.axisSolid;
    fastener.axisAt = inputs.axisAt;
    fastener.material = inputs.material; fastener.colour = inputs.colour;
    fastener.detail = inputs.detail;
    fastener.pitch = inputs.pitch;
  }
}
