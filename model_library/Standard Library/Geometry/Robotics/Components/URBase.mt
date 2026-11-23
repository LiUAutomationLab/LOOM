MT URBase {
  descriptor { usage Template; }
  naturalLanguage { summary "UR-style base with published outer diameter and bolt-circle positions. Plain cylindrical holes approximate threads; the internal carrier and pedestal are conceptual."; }
  methodSignature {
    input RotaryActuator spec source configuration.spec;
    input RigidFrame frame source configuration.frame;
    input Length radius source configuration.radius;
    input Length wall source configuration.wall;
    output Solid solid source algorithm.assembly.solid;
  }
  configuration {
    parameter RotaryActuator spec required;
    parameter RigidFrame frame required;
    parameter Length radius default 0.102 m;
    parameter Length wall default 6 mm;
  }
  algorithm {
    module Geometry.Robotics.Links.ActuatorCarrier carrier;
    carrier.spec = inputs.spec; carrier.wall = inputs.wall;
    module Geometry.Solids.PlaceSolidInFrame positioned;
    positioned.solid = carrier.solid; positioned.origin = inputs.frame.origin; positioned.axes = inputs.frame.axes;
    module Geometry.Solids.DrilledFlange plate;
    plate.outerRadius = inputs.radius; plate.innerRadius = 12 mm; plate.start = 0 m; plate.end = 18 mm;
    plate.boltRadius = if inputs.radius < 0.11 m then 90 mm else 105 mm;
    plate.holeRadius = 5 mm; plate.holeCount = 6; plate.phase = 0 deg;
    module Geometry.Solids.CylinderAlongZ pedestal;
    pedestal.radius = inputs.spec.mountRadius + inputs.spec.clearance + inputs.wall;
    pedestal.start = 18 mm; pedestal.end = inputs.frame.origin.coordinates[2] - inputs.spec.bodyLength - inputs.wall;
    module Geometry.Boolean.BooleanUnion stand;
    stand.target = plate.solid; stand.tool = pedestal.solid;
    module Geometry.Boolean.BooleanUnion assembly;
    assembly.target = stand.solid; assembly.tool = positioned.solid;
  }
}
