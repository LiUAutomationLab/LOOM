MT DHJoint {
  descriptor { usage Template; }
  naturalLanguage { summary "One DH-defined revolute joint using reusable actuator geometry and selected link construction. The first joint may be shifted along its rotation axis for its physical base envelope; DH kinematics are unchanged."; }
  methodSignature {
    implements Geometry.Robotics.Interfaces.DHJointConstructor {
      instanceName source configuration.instanceName;
      settings source configuration.settings;
      frame source configuration.frame;
      a source configuration.a;
      d source configuration.d;
      alpha source configuration.alpha;
      spec source configuration.spec;
      following source configuration.following;
      shift source configuration.shift;
      wall source configuration.wall;
      next source algorithm.kinematics.frame;
      mountFrame source algorithm.fixedFrame.frame;
      stator source algorithm.stator;
      rotor source algorithm.rotor;
      link source algorithm.link;
    }
  }
  configuration {
    parameter String instanceName default "joint";
    parameter URJointSettings settings required;
    parameter RigidFrame frame required;
    parameter Length a default 0 m;
    parameter Length d default 0 m;
    parameter Angle alpha default 0 deg;
    parameter RotaryActuator spec required;
    parameter List<RotaryActuator> following default [];
    parameter Length shift default 0 m;
    parameter Length wall default 6 mm;
  }
  algorithm {
    check inputs.settings.angle >= -360 deg and inputs.settings.angle <= 360 deg;
    module Geometry.Robotics.Kinematics.DHFrame kinematics;
    kinematics.frame = inputs.frame; kinematics.theta = inputs.settings.angle; kinematics.a = inputs.a; kinematics.d = inputs.d; kinematics.alpha = inputs.alpha;
    module Geometry.Planes.RotateFrameZ rotated;
    rotated.frame = inputs.frame; rotated.angle = inputs.settings.angle;
    let List<List<Real>> reverse = [[1 / 1,0 / 1,0 / 1],[0 / 1,-1 / 1,0 / 1],[0 / 1,0 / 1,-1 / 1]];
    module Geometry.Planes.ComposeFrame fixedFrame;
    fixedFrame.parent = inputs.frame; fixedFrame.origin = {coordinates: [0 m,0 m,inputs.shift]}; fixedFrame.axes = reverse;
    module Geometry.Planes.ComposeFrame outputFrame;
    outputFrame.parent = rotated.frame; outputFrame.origin = {coordinates: [0 m,0 m,inputs.shift]}; outputFrame.axes = reverse;
    module Geometry.Planes.ComposeFrame nextMount;
    nextMount.parent = kinematics.frame; nextMount.axes = reverse;
    nextMount.origin = {coordinates: [0 m,0 m,if count(inputs.following) == 0 then -0.021 m else 0 m]};
    module Geometry.Robotics.Actuators.RotaryActuatorGeometry local;
    local.spec = inputs.spec;
    module Geometry.Solids.PlaceSolidInFrame fixed;
    fixed.solid = local.stator; fixed.origin = fixedFrame.frame.origin; fixed.axes = fixedFrame.frame.axes;
    module Geometry.Solids.PlaceSolidInFrame moving;
    moving.solid = local.rotor; moving.origin = outputFrame.frame.origin; moving.axes = outputFrame.frame.axes;
    let RobotLinkRequest request = {start: outputFrame.frame,fixed: fixedFrame.frame,end: nextMount.frame,actuator: inputs.spec,following: inputs.following,wall: inputs.wall};
    let Solid body = invoke(inputs.settings.link, request);
    let Solid stator = labelGeometry(fixed.solid, inputs.instanceName);
    let Solid rotor = labelGeometry(moving.solid, inputs.instanceName + "/rotor");
    let Solid link = labelGeometry(body, inputs.instanceName + "/link");
  }
}
