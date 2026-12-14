MT IsoFastenerStack {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "A bolted joint through a clamped stack: the line axis starts on the top face of the stack and points through it; grip is the stack's thickness. It makes a screw or bolt (head: stack-screw is the socket head cap screw, stack-bolt the hex bolt) of the shortest standard length that clears the nut, a washer under the head, a washer under the nut and the nut. All four are listed in the bill of materials. Pair it with HoleWizard clearance holes of the same size. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: click the top rim of the hole through the stack (the axis starts on it and goes into the hole); a round face or a straight edge gives one from the end nearest the click along it."; useWhen "Use it to model a bolted joint through a clamped stack, where the axis starts on the top face and grip is the stack's thickness."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Length grip domain [0.0005 m,1 m] default 0.012 m;
    parameter String head domain ["stack-screw", "stack-bolt"] default "stack-screw";
    parameter Line axis optional;
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    module Geometry.Hardware.FastenerPart bolt;
    bolt.part = inputs.head;
    bolt.size = inputs.size;
    bolt.grip = inputs.grip;
    bolt.axis = inputs.axis;
    bolt.axisSolid = inputs.axisSolid;
    bolt.axisAt = inputs.axisAt;
    bolt.detail = inputs.detail;
    module Geometry.Hardware.FastenerPart top;
    top.part = "stack-washer-top";
    top.size = inputs.size;
    top.grip = inputs.grip;
    top.axis = inputs.axis;
    top.axisSolid = inputs.axisSolid;
    top.axisAt = inputs.axisAt;
    top.detail = inputs.detail;
    module Geometry.Hardware.FastenerPart under;
    under.part = "stack-washer-bottom";
    under.size = inputs.size;
    under.grip = inputs.grip;
    under.axis = inputs.axis;
    under.axisSolid = inputs.axisSolid;
    under.axisAt = inputs.axisAt;
    under.detail = inputs.detail;
    module Geometry.Hardware.FastenerPart nut;
    nut.part = "stack-nut";
    nut.size = inputs.size;
    nut.grip = inputs.grip;
    nut.axis = inputs.axis;
    nut.axisSolid = inputs.axisSolid;
    nut.axisAt = inputs.axisAt;
    nut.detail = inputs.detail;
    let List<Solid> parts = [];
    append bolt.solid to parts;
    append top.solid to parts;
    append under.solid to parts;
    append nut.solid to parts;
  }
}
