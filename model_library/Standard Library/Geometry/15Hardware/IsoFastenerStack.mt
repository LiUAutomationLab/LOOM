MT IsoFastenerStack {
  descriptor { version "0.2"; usage Template; }
  about { summary "A bolted joint through a clamped stack: the line axis starts on the top face of the stack and points through it; grip is the stack's thickness. Better, give the parts it goes through in clamped: the grip is then measured from them, so nut and washer stay on the faces when a plate gets thicker (grip is not used). It makes a screw or bolt (head: stack-screw is the socket head cap screw, stack-bolt the hex bolt) of the shortest standard length with at least pastNut turns of thread past the nut (2 unless you set it), a washer under the head, a washer under the nut and the nut. All four are listed in the bill of materials. Pair it with HoleWizard clearance holes of the same size. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: click the top rim of the hole through the stack (the axis starts on it and goes into the hole); a round face or a straight edge gives one from the end nearest the click along it."; useWhen "Use it to model a bolted joint through a clamped stack, where the axis starts on the top face and clamped holds the parts it goes through (or grip is the stack's thickness)."; }
  outputs {
    output List<Solid> parts source steps.parts;
  }
  parameters {
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Length grip domain [0.0005 m,1 m] default 0.012 m;
    parameter String head domain ["stack-screw", "stack-bolt"] default "stack-screw";
    parameter Line axis optional;
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter String grade domain ["", "4.6", "5.8", "8.8", "10.9", "12.9", "A2-50", "A2-70", "A4-70", "A4-80"] default "";
    parameter String coating default "";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter List<Solid> clamped default [];
    parameter Real pastNut domain [0,10] default 2;
  }
  steps {
    module Geometry.Hardware.FastenerPart bolt;
    bolt.part = inputs.head;
    bolt.size = inputs.size;
    bolt.grip = inputs.grip;
    bolt.clamped = inputs.clamped;
    bolt.pastNut = inputs.pastNut;
    bolt.axis = inputs.axis;
    bolt.axisSolid = inputs.axisSolid;
    bolt.axisAt = inputs.axisAt;
    bolt.detail = inputs.detail;
    bolt.grade = inputs.grade; bolt.coating = inputs.coating;
    module Geometry.Hardware.FastenerPart top;
    top.part = "stack-washer-top";
    top.size = inputs.size;
    top.grip = inputs.grip;
    top.clamped = inputs.clamped;
    top.axis = inputs.axis;
    top.axisSolid = inputs.axisSolid;
    top.axisAt = inputs.axisAt;
    top.detail = inputs.detail;
    top.grade = inputs.grade; top.coating = inputs.coating;
    module Geometry.Hardware.FastenerPart under;
    under.part = "stack-washer-bottom";
    under.size = inputs.size;
    under.grip = inputs.grip;
    under.clamped = inputs.clamped;
    under.axis = inputs.axis;
    under.axisSolid = inputs.axisSolid;
    under.axisAt = inputs.axisAt;
    under.detail = inputs.detail;
    under.grade = inputs.grade; under.coating = inputs.coating;
    module Geometry.Hardware.FastenerPart nut;
    nut.part = "stack-nut";
    nut.size = inputs.size;
    nut.grip = inputs.grip;
    nut.clamped = inputs.clamped;
    nut.axis = inputs.axis;
    nut.axisSolid = inputs.axisSolid;
    nut.axisAt = inputs.axisAt;
    nut.detail = inputs.detail;
    nut.grade = inputs.grade; nut.coating = inputs.coating;
    let List<Solid> parts = [];
    append bolt.solid to parts;
    append top.solid to parts;
    append under.solid to parts;
    append nut.solid to parts;
  }
}
