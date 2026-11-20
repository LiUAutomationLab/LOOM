MT ActuatorVolumes {
  descriptor { classId "6966dbafcac0e2114847bb3d94a1ffc8e6af16ef1557a0945b5f432e5df5f6a2"; usage Template; }
  naturalLanguage { summary "Reduced actuator seat volumes from a mechanical interface. Extra is a radial/rear installation allowance; mounting planes stay fixed."; }
  methodSignature {
    input RotaryActuator spec source configuration.spec;
    input Length extra source configuration.extra;
    output Solid stator source algorithm.stator.solid;
    output Solid rotor source algorithm.rotor.solid;
  }
  configuration {
    parameter RotaryActuator spec required;
    parameter Length extra default 0 m;
  }
  algorithm {
    let RotaryActuator s = inputs.spec;
    let Length e = inputs.extra;
    module Geometry.Robotics.Actuators.HousingPrism flange;
    flange.form = s.housingForm; flange.radius = s.mountRadius + e; flange.halfWidth = s.mountHalfWidth + e;
    flange.start = 0 m; flange.end = s.mountThickness + e;
    module Geometry.Robotics.Actuators.HousingPrism motor;
    motor.form = s.housingForm; motor.radius = s.bodyRadius + e; motor.halfWidth = s.bodyHalfWidth + e;
    motor.start = s.mountThickness; motor.end = s.bodyLength + e;
    module Geometry.Solids.CylinderAlongZ nose;
    nose.radius = s.pilotRadius + e; nose.start = -s.outputProjection + s.outputThickness; nose.end = 0 m;
    module Geometry.Boolean.BooleanUnion rear;
    rear.target = flange.solid; rear.tool = motor.solid;
    module Geometry.Boolean.BooleanUnion stator;
    stator.target = rear.solid; stator.tool = nose.solid;
    module Geometry.Solids.CylinderAlongZ rotor;
    rotor.radius = s.outputRadius + e; rotor.start = -s.outputProjection; rotor.end = -s.outputProjection + s.outputThickness;
  }
}
