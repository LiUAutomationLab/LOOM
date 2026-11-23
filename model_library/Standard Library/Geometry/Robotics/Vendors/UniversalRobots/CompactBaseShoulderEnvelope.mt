MT CompactBaseShoulderEnvelope {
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
      model: "UR CompactBaseShoulder envelope (approximate)",
      housingForm: "round",
      bodyRadius: 85 mm,
      bodyHalfWidth: 85 mm,
      bodyLength: 60 mm,
      mountRadius: 85 mm,
      mountHalfWidth: 85 mm,
      mountThickness: 10 mm,
      mountBoltRadius: 0 m,
      mountHoleRadius: 0 m,
      mountBoltCount: 0,
      mountPhase: 0 deg,
      pilotRadius: 68.0 mm,
      outputRadius: 66.3 mm,
      outputBoltRadius: 0 m,
      outputHoleRadius: 0 m,
      outputBoltCount: 0,
      outputPhase: 0 deg,
      outputProjection: 15 mm,
      outputThickness: 6 mm,
      boreRadius: 6 mm,
      cableReach: 95 mm,
      clearance: inputs.item
    };
  }
}
