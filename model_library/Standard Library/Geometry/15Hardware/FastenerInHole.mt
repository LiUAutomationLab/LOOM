MT FastenerInHole {
  descriptor { version "0.1"; usage Template; }
  about { summary "A standard ISO fastener seated in a hole of a part in one step: click the hole wall (at) and its opening (opening, a point at the end the head goes). The hole's axis is found from its round wall (AxisThroughRound), the head bears on the opening and the shank runs into the hole; flip turns it round. The head stays on that side when the part gets thicker; standOff is the thickness of what the head clamps onto that part (a mudguard stay, a bracket), so the head bears on top of it instead of sinking into it. The fastener is tied to the hole: move, resize or re-drill the hole and the fastener follows it when the model rebuilds. part screw (ISO 4762), bolt (ISO 4017), nut (ISO 4032) or washer (ISO 7089); size, length, material, detail and pitch as FastenerPart; torque (text, such as \"5 Nm\") is its tightening torque, kept as its Torque property for the assembly sequence and the drawings."; useWhen "Use it to place a single ISO fastener into an existing hole by selecting the hole wall and its opening."; }
  outputs {
    output Solid solid source steps.tightened.solid;
    output Line axis source steps.hole.axis;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Point opening required;
    parameter Boolean flip default false;
    parameter Length standOff domain [0 m,0.2 m] default 0 m;
    parameter String part domain ["screw", "bolt", "nut", "washer"] default "screw";
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Length length domain [0 m,1 m] default 0.02 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter String grade domain ["", "4.6", "5.8", "8.8", "10.9", "12.9", "A2-50", "A2-70", "A4-70", "A4-80"] default "";
    parameter String coating default "";
    parameter String pitch default "coarse";
    parameter String torque default "";
  }
  steps {
    module Geometry.Curves.AxisThroughRound hole;
    hole.solid = inputs.solid;
    hole.at = inputs.at;
    hole.startNear = inputs.opening;
    hole.flip = inputs.flip;
    hole.standOff = inputs.standOff;
    module Geometry.Hardware.FastenerPart fastener;
    fastener.part = inputs.part;
    fastener.size = inputs.size;
    fastener.length = inputs.length;
    fastener.axis = hole.axis;
    fastener.material = inputs.material; fastener.colour = inputs.colour;
    fastener.detail = inputs.detail;
    fastener.pitch = inputs.pitch;
    fastener.grade = inputs.grade; fastener.coating = inputs.coating;
    module Geometry.Operations.SetProperty tightened;
    tightened.solid = fastener.solid; tightened.name = "Torque"; tightened.value = inputs.torque; tightened.skipEmpty = true;
  }
}
