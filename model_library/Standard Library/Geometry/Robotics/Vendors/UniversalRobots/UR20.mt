MT UR20 {
  descriptor { usage Template; }
  naturalLanguage { summary "Nominal UR20 DH dimensions from the official UR kinematics table; base and tool interfaces from the data sheets. The selected joint envelopes are approximations. https://www.universal-robots.com/articles/ur/application-installation/dh-parameters-for-calculations-of-kinematics-and-dynamics/"; }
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
      name: "UR20",
      a: [0 m, -0.862 m, -0.7287 m, 0 m, 0 m, 0 m],
      d: [0.2363 m, 0 m, 0 m, 0.201 m, 0.1593 m, 0.1543 m],
      alpha: [90 deg,0 deg,0 deg,90 deg,-90 deg,0 deg],
      actuators: [Geometry.Robotics.Vendors.UniversalRobots.HeavyBaseShoulderEnvelope, Geometry.Robotics.Vendors.UniversalRobots.HeavyBaseShoulderEnvelope, Geometry.Robotics.Vendors.UniversalRobots.HeavyElbowEnvelope, Geometry.Robotics.Vendors.UniversalRobots.HeavyWristEnvelope, Geometry.Robotics.Vendors.UniversalRobots.HeavyWristEnvelope, Geometry.Robotics.Vendors.UniversalRobots.HeavyWristEnvelope],
      baseRadius: 0.1225 m,
      reach: 1.75 m,
      toolRadius: 50 mm,
      toolBore: 25 mm,
      toolBoltRadius: 40 mm,
      toolHoleRadius: 4 mm,
      toolHoleCount: 6
    };
  }
}
