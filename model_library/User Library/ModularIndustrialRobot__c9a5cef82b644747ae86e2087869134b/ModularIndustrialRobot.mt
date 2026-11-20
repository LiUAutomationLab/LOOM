MT ModularIndustrialRobot {
  descriptor { usage Template; }
  naturalLanguage { summary "Four to seven revolute axes with independent actuator/link constructors and named joint records. Supplier-driven receiving housings adapt at both ends. This is a conceptual geometry/FK configurator, not a load-rated robot or motion controller."; }
  methodSignature {
    input Integer axisCount source configuration.axisCount;
    input List<RobotJoint> joints source configuration.joints;
    input Length wall source configuration.wall;
    input Length clearance source configuration.clearance;
    output Solid base source algorithm.base.solid;
    output List<Solid> actuators source algorithm.actuators;
    output List<Solid> rotors source algorithm.rotors;
    output List<Solid> links source algorithm.links;
    output List<RobotJoint> jointSettings source algorithm.jointSettings;
    output List<RigidFrame> jointFrames source algorithm.frames;
    output RigidFrame toolFrame source algorithm.tool;
  }
  configuration {
    parameter Integer axisCount domain [4,7] default 6;
    parameter Length wall domain [0.003 m,0.015 m] default 0.006 m;
    parameter Length clearance domain [0.0001 m,0.003 m] default 0.001 m;
    // Inactive rows are retained when axisCount is reduced.
    parameter List<RobotJoint> joints default [
      {name: "joint_01", actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA25C, length: 0.24 m, angle: 0 deg, link: Geometry.Robotics.Links.StraightHollowLink},
      {name: "joint_02", actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA25C, length: 0.36 m, angle: -30 deg, link: Geometry.Robotics.Links.StraightHollowLink},
      {name: "joint_03", actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA17C, length: 0.32 m, angle: 60 deg, link: Geometry.Robotics.Links.StraightHollowLink},
      {name: "joint_04", actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA17C, length: 0.24 m, angle: 0 deg, link: Geometry.Robotics.Links.StraightHollowLink},
      {name: "joint_05", actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA14CMini, length: 0.22 m, angle: -30 deg, link: Geometry.Robotics.Links.StraightHollowLink},
      {name: "joint_06", actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA14CMini, length: 0.16 m, angle: 0 deg, link: Geometry.Robotics.Links.StraightHollowLink},
      {name: "joint_07", actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA14CMini, length: 0.14 m, angle: 0 deg, link: Geometry.Robotics.Links.StraightHollowLink}
    ];
  }
  algorithm {
    check count(inputs.joints) >= inputs.axisCount;
    check distinct([row.name for row in inputs.joints]);
    let RigidFrame root = {origin: {coordinates: [0 m,0 m,0.16 m]}, axes: [[1 / 1,0 / 1,0 / 1],[0 / 1,-1 / 1,0 / 1],[0 / 1,0 / 1,-1 / 1]]};
    module Geometry.Robotics.Kinematics.SerialAxisLayout layout;
    layout.count = inputs.axisCount;
    let List<RigidFrame> frames = [root];
    let List<Solid> actuators = [];
    let List<Solid> rotors = [];
    let List<Solid> links = [];
    let List<RobotJoint> jointSettings = [];
    for each i in range(inputs.axisCount) {
      let RigidFrame current = frames[i];
      let RobotJoint settings = inputs.joints[i];
      replaceable module Geometry.Robotics.Components.SerialJoint joint;
      joint.instanceName = settings.name; joint.settings = settings; joint.frame = current;
      joint.nextAxis = layout.axes[i]; joint.vertical = i == 0; joint.hasNext = i + 1 < inputs.axisCount;
      joint.nextActuator = if i + 1 < inputs.axisCount then inputs.joints[i + 1].actuator else settings.actuator;
      joint.wall = inputs.wall; joint.clearance = inputs.clearance;
      append joint.stator to actuators; append joint.rotor to rotors; append joint.link to links;
      append joint.next to frames; append settings to jointSettings;
    }
    let RotaryActuator first = invoke(inputs.joints[0].actuator, inputs.clearance);
    module Geometry.Robotics.Components.RobotBase base;
    base.spec = first; base.frame = root; base.wall = inputs.wall;
    let RigidFrame tool = frames[count(frames) - 1];
  }
  annotation {
    parameterChoices joints.actuator implements Geometry.Robotics.Interfaces.RotaryActuatorConstructor;
    parameterChoices joints.link implements Geometry.Robotics.Interfaces.RobotLinkConstructor;
    instanceView outputs.jointSettings geometry outputs.actuators overrides configuration.joints {
      loop joint "Robot joints";
      rows configuration.joints key name {actuator: Geometry.Robotics.Vendors.HarmonicDrive.FHA17C, length: 0.3 m, angle: 0 deg, link: Geometry.Robotics.Links.StraightHollowLink};
    }
  }
}
