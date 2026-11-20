MT FHA17C {
  descriptor { classId "b618065fdda1087f2719782788114481f82db8d1f41fe038ef7bd360b38f679c"; usage Template; }
  naturalLanguage { summary "Nominal mechanical interface from the manufacturer drawing. Reduced external geometry; threads, exact casting fillets and electrical internals are not represented."; }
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
      model: "FHA-17C (standard, no brake)",
      housingForm: "round",
      bodyRadius: 53 mm,
      bodyHalfWidth: 53 mm,
      bodyLength: 57 mm,
      mountRadius: 64 mm,
      mountHalfWidth: 64 mm,
      mountThickness: 12 mm,
      mountBoltRadius: 59 mm,
      mountHoleRadius: 2.8 mm,
      mountBoltCount: 6,
      mountPhase: 0 deg,
      pilotRadius: 52.5 mm,
      outputRadius: 35 mm,
      outputBoltRadius: 30 mm,
      outputHoleRadius: 2.5 mm,
      outputBoltCount: 6,
      outputPhase: 0 deg,
      outputProjection: 21 mm,
      outputThickness: 5.5 mm,
      boreRadius: 9 mm,
      cableReach: 68 mm,
      clearance: inputs.item
    };
  }
}
