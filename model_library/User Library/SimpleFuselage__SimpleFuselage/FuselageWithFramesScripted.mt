MT FuselageWithFramesScripted {
  descriptor { usage Template; }
  naturalLanguage { summary "The same hollow ring frames as FuselageWithFrames, written directly as a for each loop that calls RingFrame once per station."; }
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
    output List<Solid> frames source algorithm.frames;
    output List<Length> stations source algorithm.stations;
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

    let Length frameSpacing = inputs.length / (inputs.frameCount + 1);
    check inputs.frameThickness < frameSpacing;
    let List<Solid> frames = [];
    let List<Length> stations = [];

    // Instantiate the RingFrame MT once per station and collect its solid.
    for each frameIndex in range(inputs.frameCount) {
      let Length station = (frameIndex + 1) * frameSpacing;
      module SimpleFuselage.library.RingFrame frame;
      frame.positions = fuselage.positions;
      frame.radii = fuselage.radii;
      frame.heights = fuselage.heights;
      frame.station = station;
      frame.thickness = inputs.frameThickness;
      frame.depth = inputs.frameDepth;
      append frame.solid to frames;
      append station to stations;
    }

    outputs.fuselage.visibility = false;
    outputs.frames.visibility = true;
  }
}
