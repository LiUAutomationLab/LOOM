MT UniversalRobot {
  descriptor { usage Template; }
  naturalLanguage { summary "UR8 Long, UR15, UR18, UR20 and UR30 nominal DH configurations with independent joint settings. Published kinematics and tool/base interfaces; conceptual joint envelopes and adaptive hollow links, not manufacturer internal CAD or a controller."; }
  methodSignature {
    input Method<Length,URRobotSpec> model source configuration.model;
    input List<URJointSettings> joints source configuration.joints;
    input Length wall source configuration.wall;
    input Length clearance source configuration.clearance;
    output Solid base source algorithm.base.solid;
    output List<Solid> actuators source algorithm.actuators;
    output List<Solid> rotors source algorithm.rotors;
    output List<Solid> links source algorithm.links;
    output Solid tool source algorithm.tool.solid;
    output List<URJointSettings> jointSettings source algorithm.jointSettings;
    output List<RotaryActuator> actuatorSpecs source algorithm.selected;
    output List<RigidFrame> jointFrames source algorithm.frames;
    output RigidFrame toolFrame source algorithm.toolFrame;
  }
  configuration {
    parameter Method<Length,URRobotSpec> model default Geometry.Robotics.Vendors.UniversalRobots.UR15;
    parameter Length wall domain [3 mm,10 mm] default 6 mm;
    parameter Length clearance domain [0.1 mm,3 mm] default 1 mm;
    parameter List<URJointSettings> joints default [
      {name: "base_joint", angle: 0 deg, lengthScale: 1, offsetScale: 1, actuator: [], link: Geometry.Robotics.Links.RoundHollowLink},
      {name: "shoulder", angle: -90 deg, lengthScale: 1, offsetScale: 1, actuator: [], link: Geometry.Robotics.Links.RoundHollowLink},
      {name: "elbow", angle: 90 deg, lengthScale: 1, offsetScale: 1, actuator: [], link: Geometry.Robotics.Links.RoundHollowLink},
      {name: "wrist_1", angle: -90 deg, lengthScale: 1, offsetScale: 1, actuator: [], link: Geometry.Robotics.Links.RoundHollowLink},
      {name: "wrist_2", angle: -90 deg, lengthScale: 1, offsetScale: 1, actuator: [], link: Geometry.Robotics.Links.RoundHollowLink},
      {name: "wrist_3", angle: 0 deg, lengthScale: 1, offsetScale: 1, actuator: [], link: Geometry.Robotics.Links.RoundHollowLink}
    ];
  }
  algorithm {
    check count(inputs.joints) == 6 and distinct([row.name for row in inputs.joints]);
    let List<URJointSettings> jointSettings = inputs.joints;
    let URRobotSpec model = invoke(inputs.model, inputs.clearance);
    let List<RotaryActuator> selected = [];
    for each i in range(6) {
      let URJointSettings row = inputs.joints[i];
      check row.lengthScale >= 0.5 and row.lengthScale <= 1.5 and row.offsetScale >= 0.5 and row.offsetScale <= 1.5;
      let Method<Length,RotaryActuator> factory = if count(row.actuator) == 0 then model.actuators[i] else row.actuator[0];
      let RotaryActuator actuator = invoke(factory, inputs.clearance);
      append actuator to selected;
    }
    let RigidFrame origin = {origin: {coordinates: [0 m,0 m,0 m]},axes: [[1 / 1,0 / 1,0 / 1],[0 / 1,1 / 1,0 / 1],[0 / 1,0 / 1,1 / 1]]};
    let List<RigidFrame> frames = [origin];
    let List<RigidFrame> mounts = [];
    let List<Solid> actuators = [];
    let List<Solid> rotors = [];
    let List<Solid> links = [];
    for each i in range(6) {
      let RigidFrame current = frames[i];
      let List<RotaryActuator> following = [];
      if i < 5 { append selected[i + 1] to following; }
      replaceable module Geometry.Robotics.Components.DHJoint joint;
      joint.instanceName = inputs.joints[i].name; joint.settings = inputs.joints[i]; joint.frame = current;
      joint.a = model.a[i] * inputs.joints[i].lengthScale; joint.d = model.d[i] * inputs.joints[i].offsetScale; joint.alpha = model.alpha[i];
      joint.spec = selected[i]; joint.following = following;
      joint.shift = if i == 0 then (if 0.45 * model.d[0] > selected[0].bodyLength + inputs.wall + 25 mm then 0.45 * model.d[0] else selected[0].bodyLength + inputs.wall + 25 mm) else 0 m;
      joint.wall = inputs.wall;
      append joint.next to frames; append joint.mountFrame to mounts;
      append joint.stator to actuators; append joint.rotor to rotors; append joint.link to links;
    }
    module Geometry.Robotics.Components.URBase base;
    base.spec = selected[0]; base.frame = mounts[0]; base.radius = model.baseRadius; base.wall = inputs.wall;
    let RigidFrame toolFrame = frames[6];
    module Geometry.Robotics.Components.URToolFlange tool;
    tool.model = model; tool.frame = toolFrame;
  }
  annotation {
    parameterChoices joints.actuator implements Geometry.Robotics.Interfaces.RotaryActuatorConstructor;
    parameterChoices joints.link implements Geometry.Robotics.Interfaces.RobotLinkConstructor;
    instanceView outputs.jointSettings geometry outputs.actuators overrides configuration.joints {
      loop joint "UR joints";
      rows configuration.joints key name {angle: 0 deg,lengthScale: 1,offsetScale: 1,actuator: [],link: Geometry.Robotics.Links.RoundHollowLink};
    }
  }
}
