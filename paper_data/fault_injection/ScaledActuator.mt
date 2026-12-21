MT ScaledActuator {
  descriptor { usage Template; }
  naturalLanguage { summary "Hypothetical test actuator: the FHA-25C envelope scaled by 1.25. Not a catalogue product."; }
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
      model: "Scaled test actuator",
      housingForm: "round",
      bodyRadius: 76.88 mm,
      bodyHalfWidth: 76.88 mm,
      bodyLength: 81.88 mm,
      mountRadius: 96.88 mm,
      mountHalfWidth: 96.88 mm,
      mountThickness: 18.75 mm,
      mountBoltRadius: 88.75 mm,
      mountHoleRadius: 4.25 mm,
      mountBoltCount: 8,
      mountPhase: 22.5 deg,
      pilotRadius: 78.12 mm,
      outputRadius: 53.12 mm,
      outputBoltRadius: 46.25 mm,
      outputHoleRadius: 3.75 mm,
      outputBoltCount: 8,
      outputPhase: 0 deg,
      outputProjection: 31.25 mm,
      outputThickness: 6.25 mm,
      boreRadius: 20 mm,
      cableReach: 96.25 mm,
      clearance: inputs.item
    };
  }
}
