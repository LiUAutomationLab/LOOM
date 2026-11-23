MT HeavyWristEnvelope {
  descriptor { usage Template; }
  naturalLanguage { summary "Conceptual UR-style joint envelope, not a measured internal actuator or a procurement part. Radii, lengths and internal bore are design assumptions; no undocumented bolt holes are invented."; }
  methodSignature {
    implements Geometry.Robotics.Interfaces.RotaryActuatorConstructor {
      item source configuration.item;
      result source algorithm.result;
    }
  }
  configuration {
    parameter Length item default 1 mm;
  }
  algorithm {
    check inputs.item >= 0 m and inputs.item <= 0.005 m;
    let RotaryActuator result = {
      model: "UR HeavyWrist envelope (approximate)",
      housingForm: "round",
      bodyRadius: 48 mm,
      bodyHalfWidth: 48 mm,
      bodyLength: 45 mm,
      mountRadius: 48 mm,
      mountHalfWidth: 48 mm,
      mountThickness: 10 mm,
      mountBoltRadius: 0 m,
      mountHoleRadius: 0 m,
      mountBoltCount: 0,
      mountPhase: 0 deg,
      pilotRadius: 38.4 mm,
      outputRadius: 37.44 mm,
      outputBoltRadius: 0 m,
      outputHoleRadius: 0 m,
      outputBoltCount: 0,
      outputPhase: 0 deg,
      outputProjection: 15 mm,
      outputThickness: 6 mm,
      boreRadius: 6 mm,
      cableReach: 58 mm,
      clearance: inputs.item
    };
  }
}
