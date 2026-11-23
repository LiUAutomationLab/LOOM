MT HeavyBaseShoulderEnvelope {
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
      model: "UR HeavyBaseShoulder envelope (approximate)",
      housingForm: "round",
      bodyRadius: 100 mm,
      bodyHalfWidth: 100 mm,
      bodyLength: 75 mm,
      mountRadius: 100 mm,
      mountHalfWidth: 100 mm,
      mountThickness: 10 mm,
      mountBoltRadius: 0 m,
      mountHoleRadius: 0 m,
      mountBoltCount: 0,
      mountPhase: 0 deg,
      pilotRadius: 80.0 mm,
      outputRadius: 78.0 mm,
      outputBoltRadius: 0 m,
      outputHoleRadius: 0 m,
      outputBoltCount: 0,
      outputPhase: 0 deg,
      outputProjection: 15 mm,
      outputThickness: 6 mm,
      boreRadius: 6 mm,
      cableReach: 110 mm,
      clearance: inputs.item
    };
  }
}
