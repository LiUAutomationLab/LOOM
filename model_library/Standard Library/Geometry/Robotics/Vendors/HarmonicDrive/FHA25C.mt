MT FHA25C {
  descriptor { classId "ee73f18618681c985338efffe70292b9d3f4cad127dc428237d6c6489e251655"; usage Template; }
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
      model: "FHA-25C (standard, no brake)",
      housingForm: "round",
      bodyRadius: 61.5 mm,
      bodyHalfWidth: 61.5 mm,
      bodyLength: 65.5 mm,
      mountRadius: 77.5 mm,
      mountHalfWidth: 77.5 mm,
      mountThickness: 15 mm,
      mountBoltRadius: 71 mm,
      mountHoleRadius: 3.4 mm,
      mountBoltCount: 8,
      mountPhase: 22.5 deg,
      pilotRadius: 62.5 mm,
      outputRadius: 42.5 mm,
      outputBoltRadius: 37 mm,
      outputHoleRadius: 3 mm,
      outputBoltCount: 8,
      outputPhase: 0 deg,
      outputProjection: 25 mm,
      outputThickness: 5 mm,
      boreRadius: 16 mm,
      cableReach: 77 mm,
      clearance: inputs.item
    };
  }
}
