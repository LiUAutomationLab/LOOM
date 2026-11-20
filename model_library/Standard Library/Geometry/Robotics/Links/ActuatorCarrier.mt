MT ActuatorCarrier {
  descriptor { classId "9f32e8bff2659e99b24a6f03a9ababa9eceef0ad008d4e6358128c5002ed0824"; usage Template; }
  naturalLanguage { summary "A stepped actuator receiving housing with supplier-driven round/clipped-square seats, pilot opening, mounting holes and a rear/side service opening."; }
  methodSignature {
    input RotaryActuator spec source configuration.spec;
    input Length wall source configuration.wall;
    output Solid solid source algorithm.drilled;
  }
  configuration {
    parameter RotaryActuator spec required;
    parameter Length wall default 6 mm;
  }
  algorithm {
    let RotaryActuator s = inputs.spec;
    let Length allowance = s.clearance + inputs.wall;
    check inputs.wall >= 0.003 m and inputs.wall <= 0.015 m;
    module Geometry.Robotics.Actuators.HousingPrism front;
    front.form = s.housingForm; front.radius = s.mountRadius + allowance; front.halfWidth = s.mountHalfWidth + allowance;
    front.start = -inputs.wall; front.end = s.mountThickness + inputs.wall;
    module Geometry.Robotics.Actuators.HousingPrism back;
    back.form = s.housingForm; back.radius = s.bodyRadius + allowance; back.halfWidth = s.bodyHalfWidth + allowance;
    back.start = s.mountThickness; back.end = s.bodyLength + inputs.wall;
    module Geometry.Boolean.BooleanUnion blank;
    blank.target = front.solid; blank.tool = back.solid;
    module Geometry.Robotics.Actuators.HousingPrism seatFront;
    seatFront.form = s.housingForm; seatFront.radius = s.mountRadius + s.clearance; seatFront.halfWidth = s.mountHalfWidth + s.clearance;
    seatFront.start = 0 m; seatFront.end = s.mountThickness + s.clearance;
    module Geometry.Robotics.Actuators.HousingPrism seatBack;
    seatBack.form = s.housingForm; seatBack.radius = s.bodyRadius + s.clearance; seatBack.halfWidth = s.bodyHalfWidth + s.clearance;
    seatBack.start = s.mountThickness; seatBack.end = s.bodyLength + inputs.wall + 0.001 m;
    module Geometry.Boolean.BooleanDifference first;
    first.target = blank.solid; first.tool = seatFront.solid;
    module Geometry.Boolean.BooleanDifference second;
    second.target = first.solid; second.tool = seatBack.solid;
    module Geometry.Solids.CylinderAlongZ pilot;
    pilot.radius = s.pilotRadius + s.clearance; pilot.start = -inputs.wall - 0.001 m; pilot.end = s.bodyLength + inputs.wall + 0.001 m;
    module Geometry.Boolean.BooleanDifference openPilot;
    openPilot.target = second.solid; openPilot.tool = pilot.solid;
    let List<Solid> stages = [openPilot.solid];
    for each i in range(s.mountBoltCount) {
      let Solid previous = stages[count(stages) - 1];
      let Angle a = s.mountPhase + i * 360 deg / s.mountBoltCount;
      let Length x = s.mountBoltRadius * cos(a); let Length y = s.mountBoltRadius * sin(a);
      module Geometry.Solids.Cylinder hole;
      hole.axis = {startPoint: {coordinates: [x,y,-inputs.wall - 0.001 m]},endPoint: {coordinates: [x,y,0.001 m]}};
      hole.radius = s.mountHoleRadius + 0.00025 m;
      module Geometry.Boolean.BooleanDifference cut;
      cut.target = previous; cut.tool = hole.solid; append cut.solid to stages;
    }
    module Geometry.Solids.BoxSolid cableWindow;
    cableWindow.minimum = {coordinates: [-0.018 m,s.bodyHalfWidth - 0.005 m,0.5 * s.bodyLength]};
    cableWindow.maximum = {coordinates: [0.018 m,s.cableReach + allowance + 0.02 m,s.bodyLength + inputs.wall + 0.001 m]};
    module Geometry.Boolean.BooleanDifference service;
    service.target = stages[count(stages) - 1]; service.tool = cableWindow.solid;
    let Solid drilled = service.solid;
  }
}
