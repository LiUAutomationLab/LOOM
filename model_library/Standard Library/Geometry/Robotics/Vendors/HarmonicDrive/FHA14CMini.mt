MT FHA14CMini {
  descriptor { classId "a62cd9b7f28faffa3824fb13e0c27ec7ad919bbd53ef5675b442d3160ef1143f"; usage Template; }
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
      model: "FHA-14C Mini (US200, side cable)",
      housingForm: "clippedSquare",
      bodyRadius: 50 mm,
      bodyHalfWidth: 37.5 mm,
      bodyLength: 47.5 mm,
      mountRadius: 50 mm,
      mountHalfWidth: 37.5 mm,
      mountThickness: 15 mm,
      mountBoltRadius: 44 mm,
      mountHoleRadius: 2.75 mm,
      mountBoltCount: 4,
      mountPhase: 45 deg,
      pilotRadius: 37 mm,
      outputRadius: 26.25 mm,
      outputBoltRadius: 22 mm,
      outputHoleRadius: 2.5 mm,
      outputBoltCount: 6,
      outputPhase: 0 deg,
      outputProjection: 18.5 mm,
      outputThickness: 3.5 mm,
      boreRadius: 6.75 mm,
      cableReach: 52.5 mm,
      clearance: inputs.item
    };
  }
}
