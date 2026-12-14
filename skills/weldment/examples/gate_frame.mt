// expected volume: 2024640.0 mm3
// Volume = 444 mm2 (SHS 40x40x3 section, 40^2-34^2) * (2*(1000+800) mitred frame on its centre lines + (1000-40) rail butted between the sides) = 2024640 mm3.
MT GateFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (weldment): a gate frame. The centre lines are one sketch (the skeleton): the outer rectangle and the middle rail; one member set of square tube runs along them, mitred at the corners and butted square where the rail meets the sides. Each member is its own body in the cut list."; }
  methodSignature {
    values configuration;
    output List<Solid> frame source algorithm.frame.members;
  }
  configuration {
    parameter Length width domain [0.2 m,5 m] default 1 m;
    parameter Length height domain [0.2 m,5 m] default 0.8 m;
  }
  algorithm {
    // Skeleton: every centre line of the frame in one sketch, in the gate's plane: the outer rectangle and the middle rail
    module Geometry.Planes.StandardPlane gatePlane;
    gatePlane.orientation = "XZ";
    module Geometry.Sketches.Sketch skeleton;
    skeleton.plane = gatePlane.plane;
    skeleton.entities = [
      "rectangle edge O #0 #1",
      "point p 0 0.4", "point q 1 0.4", "line rail p q",
      "online p edge.s4", "online q edge.s2", "horizontal rail", "dim dy O p #2"
    ];
    skeleton.dimensions = [inputs.width, inputs.height, inputs.height / 2];

    // Members: one standard section along every line, mitred at the corners, the rail butted square into the sides
    module Geometry.Weldments.StructuralMember frame;
    frame.paths = skeleton.lines; frame.size = "SHS 40x40x3"; frame.corner = "miter";
  }
}
