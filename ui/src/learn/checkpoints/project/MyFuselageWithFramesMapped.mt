MT MyFuselageWithFramesMapped {
  descriptor { usage Template; }
  naturalLanguage { summary "My fuselage with hollow ring frames from the nose to the tail, made with library collections instead of a written-out loop: a list of [station, thickness, depth] triples, and Collections.Maps.Map calling TubeFrame once per triple through the TubeFrameFromItem adapter."; }
  methodSignature {
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Length noseLength source configuration.noseLength;
    value Length tailLength source configuration.tailLength;
    value Length tailRadius source configuration.tailRadius;
    value Length tailUpsweep source configuration.tailUpsweep;
    value Integer frameCount source configuration.frameCount;
    value Length frameThickness source configuration.frameThickness;
    value Length frameDepth source configuration.frameDepth;
    output Solid fuselage source algorithm.fuselage.solid;
    output List<Solid> frames source algorithm.frames.results;
  }
  configuration {
    parameter Length length domain [1 m, 100 m] default 12 m;
    parameter Length radius domain [0.1 m, 10 m] default 1 m;
    parameter Length noseLength domain [0.1 m, 50 m] default 2.5 m;
    parameter Length tailLength domain [0.1 m, 50 m] default 4 m;
    parameter Length tailRadius domain [0.01 m, 10 m] default 0.2 m;
    parameter Length tailUpsweep domain [-5 m, 5 m] default 0.6 m;
    parameter Integer frameCount domain [1, 60] default 15;
    parameter Length frameThickness domain [0.001 m, 1 m] default 0.04 m;
    parameter Length frameDepth domain [0.001 m, 1 m] default 0.08 m;
  }
  algorithm {
    module FuselageTutorial.MyFuselage fuselage;
    fuselage.length = inputs.length;
    fuselage.radius = inputs.radius;
    fuselage.noseLength = inputs.noseLength;
    fuselage.tailLength = inputs.tailLength;
    fuselage.tailRadius = inputs.tailRadius;
    fuselage.tailUpsweep = inputs.tailUpsweep;

    // Equal gaps from the nose to the tail.
    let Length frameSpacing = inputs.length / (inputs.frameCount + 1);
    check inputs.frameThickness < frameSpacing;

    // The data: one triple per frame, [station, thickness, depth].
    let List<List<Length>> frameParameters = [
      [(index + 1) * frameSpacing, inputs.frameThickness, inputs.frameDepth] for index in range(inputs.frameCount)
    ];

    // The method: TubeFrame through its adapter, with the fuselage's section
    // lists as the context every frame shares.
    module Collections.Maps.Map<List<Length>, Solid> frames;
    frames.items = frameParameters;
    frames.method = bind(FuselageTutorial.TubeFrameFromItem, [fuselage.positions, fuselage.radii, fuselage.heights]);
  }
}
