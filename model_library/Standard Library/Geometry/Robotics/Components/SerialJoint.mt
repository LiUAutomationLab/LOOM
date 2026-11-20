MT SerialJoint {
  descriptor { classId "c4764cb236d3f9be48792aee65f086815bc895fd19b58d5316190c94d87e0607"; usage Template; }
  naturalLanguage { summary "One explicit stator/rotor/link unit. Actuator and link constructors are selected independently through typed MT values for this named instance."; }
  methodSignature {
    implements Geometry.Robotics.Interfaces.SerialJointConstructor {
      instanceName source configuration.instanceName;
      settings source configuration.settings;
      frame source configuration.frame;
      nextAxis source configuration.nextAxis;
      vertical source configuration.vertical;
      hasNext source configuration.hasNext;
      nextActuator source configuration.nextActuator;
      wall source configuration.wall;
      clearance source configuration.clearance;
      stator source algorithm.namedStator;
      rotor source algorithm.namedRotor;
      link source algorithm.namedLink;
      next source algorithm.next.frame;
      spec source algorithm.spec;
    }
  }
  configuration {
    parameter String instanceName default "joint";
    parameter RobotJoint settings required;
    parameter RigidFrame frame required;
    parameter String nextAxis default "Z";
    parameter Boolean vertical default false;
    parameter Boolean hasNext default false;
    parameter Method<Length,RotaryActuator> nextActuator default Geometry.Robotics.Vendors.HarmonicDrive.FHA17C;
    parameter Length wall default 6 mm;
    parameter Length clearance default 1 mm;
  }
  algorithm {
    let RotaryActuator spec = invoke(inputs.settings.actuator, inputs.clearance);
    check inputs.settings.length >= 0.08 m and inputs.settings.length <= 2 m;
    check inputs.settings.angle >= -175 deg and inputs.settings.angle <= 175 deg;
    let List<RotaryActuator> following = [];
    if inputs.hasNext {
      let RotaryActuator nextSpec = invoke(inputs.nextActuator, inputs.clearance);
      check inputs.settings.length > spec.outputRadius + nextSpec.mountRadius + 2 * inputs.wall;
      append nextSpec to following;
    }
    module Geometry.Planes.RotateFrameZ rotated;
    rotated.frame = inputs.frame; rotated.angle = inputs.settings.angle;
    module Geometry.Robotics.Kinematics.NextJointFrame next;
    next.frame = rotated.frame; next.length = inputs.settings.length; next.axis = inputs.nextAxis; next.vertical = inputs.vertical;
    module Geometry.Robotics.Actuators.RotaryActuatorGeometry actuator;
    actuator.spec = spec;
    module Geometry.Solids.PlaceSolidInFrame fixed;
    fixed.solid = actuator.stator; fixed.origin = inputs.frame.origin; fixed.axes = inputs.frame.axes;
    module Geometry.Solids.PlaceSolidInFrame moving;
    moving.solid = actuator.rotor; moving.origin = rotated.frame.origin; moving.axes = rotated.frame.axes;
    let RobotLinkRequest request = {start: rotated.frame,fixed: inputs.frame,end: next.frame,actuator: spec,following: following,wall: inputs.wall};
    let Solid link = invoke(inputs.settings.link, request);
    let Solid namedStator = labelGeometry(fixed.solid, inputs.instanceName);
    let Solid namedRotor = labelGeometry(moving.solid, inputs.instanceName + "/rotor");
    let Solid namedLink = labelGeometry(link, inputs.instanceName + "/link");
  }
}
