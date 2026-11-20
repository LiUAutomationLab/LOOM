MT FuselageWithFrames {
  descriptor { usage Template; }
  naturalLanguage { summary "One shared SimpleFuselage and an ordered collection of hollow ring frames from the nose to the tail. LengthSeries supplies the stations; Loop invokes the RingFrame MT at each station through the RingFrameFromItem adapter."; }
  methodSignature {
    input Length length source configuration.length;
    input Length radius source configuration.radius;
    input Length noseLength source configuration.noseLength;
    input Length tailLength source configuration.tailLength;
    input Length tailRadius source configuration.tailRadius;
    input Length tailUpsweep source configuration.tailUpsweep;
    input Integer frameCount source configuration.frameCount;
    input Length frameThickness source configuration.frameThickness;
    input Length frameDepth source configuration.frameDepth;
    output Solid fuselage source algorithm.fuselage.solid;
    output List<Solid> frames source algorithm.frames.results;
    output List<Length> stations source algorithm.stations.values;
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
    module SimpleFuselage.SimpleFuselage fuselage;
    fuselage.length = inputs.length;
    fuselage.radius = inputs.radius;
    fuselage.noseLength = inputs.noseLength;
    fuselage.tailLength = inputs.tailLength;
    fuselage.tailRadius = inputs.tailRadius;
    fuselage.tailUpsweep = inputs.tailUpsweep;

    // Frames along the whole fuselage, nose to tail, with equal gaps.
    let Length frameSpacing = inputs.length / (inputs.frameCount + 1);
    check inputs.frameThickness < frameSpacing;
    module Collections.LengthSeries stations;
    stations.start = frameSpacing;
    stations.step = frameSpacing;
    stations.count = inputs.frameCount;

    // Each triple names one frame: station, thickness and depth. The
    // fuselage's section lists are shared by every frame.
    let List<List<Length>> frameParameters = [
      [station, inputs.frameThickness, inputs.frameDepth] for station in stations.values
    ];
    module Collections.Loop<List<Length>, Solid> frames;
    frames.items = frameParameters;
    frames.method = bind(SimpleFuselage.library.RingFrameFromItem, [fuselage.positions, fuselage.radii, fuselage.heights]);

    outputs.fuselage.visibility = false;
    outputs.frames.visibility = true;
  }
}
