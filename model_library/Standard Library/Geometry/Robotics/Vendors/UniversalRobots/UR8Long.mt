MT UR8Long {
  descriptor { usage Template; }
  naturalLanguage { summary "Nominal UR8Long DH dimensions from the official UR kinematics table; base and tool interfaces from the data sheets. The selected joint envelopes are approximations. https://www.universal-robots.com/articles/ur/application-installation/dh-parameters-for-calculations-of-kinematics-and-dynamics/"; }
  methodSignature {
    implements Geometry.Robotics.Interfaces.URRobotConstructor {
      item source configuration.item;
      result source algorithm.result;
    }
  }
  configuration {
    parameter Length item default 1 mm;
  }
  algorithm {
    let URRobotSpec result = {
      name: "UR8Long",
      a: [0 m, -0.8989 m, -0.7149 m, 0 m, 0 m, 0 m],
      d: [0.2186 m, 0 m, 0 m, 0.1824 m, 0.1361 m, 0.1434 m],
      alpha: [90 deg,0 deg,0 deg,90 deg,-90 deg,0 deg],
      actuators: [Geometry.Robotics.Vendors.UniversalRobots.CompactBaseShoulderEnvelope, Geometry.Robotics.Vendors.UniversalRobots.CompactBaseShoulderEnvelope, Geometry.Robotics.Vendors.UniversalRobots.CompactElbowEnvelope, Geometry.Robotics.Vendors.UniversalRobots.CompactWristEnvelope, Geometry.Robotics.Vendors.UniversalRobots.CompactWristEnvelope, Geometry.Robotics.Vendors.UniversalRobots.CompactWristEnvelope],
      baseRadius: 0.102 m,
      reach: 1.75 m,
      toolRadius: 31.5 mm,
      toolBore: 15.75 mm,
      toolBoltRadius: 25 mm,
      toolHoleRadius: 3 mm,
      toolHoleCount: 4
    };
  }
}
