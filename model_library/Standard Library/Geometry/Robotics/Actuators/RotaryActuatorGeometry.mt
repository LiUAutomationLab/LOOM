MT RotaryActuatorGeometry {
  descriptor { classId "b88faa776904f2ecb5d571bc3650b571016f69f100e9307f5c3453de1fd08aed"; usage Template; }
  naturalLanguage { summary "Native stator and rotating flange, including the documented nominal bolt circles and bore. Actuator internals are deliberately represented by reduced seat geometry."; }
  methodSignature {
    input RotaryActuator spec source configuration.spec;
    output Solid stator source algorithm.fixed;
    output Solid rotor source algorithm.output.solid;
  }
  configuration {
    parameter RotaryActuator spec required;
  }
  algorithm {
    let RotaryActuator s = inputs.spec;
    module Geometry.Robotics.Actuators.ActuatorVolumes volume;
    volume.spec = s;
    module Geometry.Solids.CylinderAlongZ bore;
    bore.radius = s.boreRadius; bore.start = -s.outputProjection - 0.001 m; bore.end = s.bodyLength + 0.001 m;
    module Geometry.Boolean.BooleanDifference hollow;
    hollow.target = volume.stator; hollow.tool = bore.solid;
    let List<Solid> stages = [hollow.solid];
    for each i in range(s.mountBoltCount) {
      let Solid previous = stages[count(stages) - 1];
      let Angle a = s.mountPhase + i * 360 deg / s.mountBoltCount;
      let Length x = s.mountBoltRadius * cos(a); let Length y = s.mountBoltRadius * sin(a);
      module Geometry.Solids.Cylinder hole;
      hole.axis = {startPoint: {coordinates: [x,y,-0.0001 m]},endPoint: {coordinates: [x,y,s.mountThickness + 0.0001 m]}};
      hole.radius = s.mountHoleRadius;
      module Geometry.Boolean.BooleanDifference cut;
      cut.target = previous; cut.tool = hole.solid; append cut.solid to stages;
    }
    let Solid fixed = stages[count(stages) - 1];
    module Geometry.Solids.DrilledFlange output;
    output.outerRadius = s.outputRadius; output.innerRadius = s.boreRadius;
    output.start = -s.outputProjection; output.end = -s.outputProjection + s.outputThickness;
    output.boltRadius = s.outputBoltRadius; output.holeRadius = s.outputHoleRadius;
    output.holeCount = s.outputBoltCount; output.phase = s.outputPhase;
  }
}
