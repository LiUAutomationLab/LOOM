MT RobotBase {
  descriptor { classId "58573050d2990546173ab0438422cbd41a0d72ad460aafb625beba83acf0e035"; usage Template; }
  naturalLanguage { summary "Base plate, pedestal and a receiving housing derived from the selected first actuator. Its down-facing stator leaves the rotor facing upward."; }
  methodSignature {
    input RotaryActuator spec source configuration.spec;
    input RigidFrame frame source configuration.frame;
    input Length wall source configuration.wall;
    output Solid solid source algorithm.assembly.solid;
  }
  configuration {
    parameter RotaryActuator spec required;
    parameter RigidFrame frame required;
    parameter Length wall default 6 mm;
  }
  algorithm {
    module Geometry.Robotics.Links.ActuatorCarrier carrier;
    carrier.spec = inputs.spec; carrier.wall = inputs.wall;
    module Geometry.Solids.PlaceSolidInFrame positioned;
    positioned.solid = carrier.solid; positioned.origin = inputs.frame.origin; positioned.axes = inputs.frame.axes;
    module Geometry.Solids.CylinderAlongZ plate;
    plate.radius = 0.15 m; plate.start = 0 m; plate.end = 0.04 m;
    module Geometry.Solids.CylinderAlongZ pedestal;
    pedestal.radius = inputs.spec.mountRadius + inputs.spec.clearance + inputs.wall;
    pedestal.start = 0.04 m; pedestal.end = inputs.frame.origin.coordinates[2] - inputs.spec.bodyLength - inputs.wall;
    module Geometry.Boolean.BooleanUnion stand;
    stand.target = plate.solid; stand.tool = pedestal.solid;
    module Geometry.Boolean.BooleanUnion assembly;
    assembly.target = stand.solid; assembly.tool = positioned.solid;
  }
}
