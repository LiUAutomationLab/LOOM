MT FuselageStructure {
  descriptor { usage Template; }
  naturalLanguage { summary "SimpleFuselage with hollow ring frames from the nose to the tail and stringers around it, in two for-each loops. Both follow the fuselage's section lists from the nose to the tail. Frames near the wing are made heavier with an if-then-else expression."; }
  methodSignature {
    input Length length source configuration.length;
    input Length radius source configuration.radius;
    input Length noseLength source configuration.noseLength;
    input Length tailLength source configuration.tailLength;
    input Length tailRadius source configuration.tailRadius;
    input Length tailUpsweep source configuration.tailUpsweep;
    input Integer frameCount source configuration.frameCount;
    input Integer stringerCount source configuration.stringerCount;
    output Solid fuselage source algorithm.fuselage.solid;
    output List<Solid> frames source algorithm.frames;
    output List<Solid> stringers source algorithm.stringers;
  }
  configuration {
    parameter Length length domain [1 m, 100 m] default 12 m;
    parameter Length radius domain [0.1 m, 10 m] default 1 m;
    parameter Length noseLength domain [0.1 m, 50 m] default 2.5 m;
    parameter Length tailLength domain [0.1 m, 50 m] default 4 m;
    parameter Length tailRadius domain [0.01 m, 10 m] default 0.2 m;
    parameter Length tailUpsweep domain [-5 m, 5 m] default 0.6 m;
    parameter Integer frameCount domain [1, 60] default 15;
    parameter Integer stringerCount domain [1, 64] default 12;
  }
  algorithm {
    module SimpleFuselage.SimpleFuselage fuselage;
    fuselage.length = inputs.length;
    fuselage.radius = inputs.radius;
    fuselage.noseLength = inputs.noseLength;
    fuselage.tailLength = inputs.tailLength;
    fuselage.tailRadius = inputs.tailRadius;
    fuselage.tailUpsweep = inputs.tailUpsweep;

    // Structural sizes kept in the MT, so the configuration stays at eight controls.
    let Length frameThickness = 0.04 m;
    let Length frameDepth = 0.08 m;
    let Length stringerDepth = 0.05 m;
    let Length stringerWidth = 0.03 m;
    let Length wingStation = inputs.length * 0.45;

    // Frames: hollow rings with equal gaps from the nose to the tail; the
    // two frames closest to the wing station are twice as thick.
    let Length frameSpacing = inputs.length / (inputs.frameCount + 1);
    check 2 * frameThickness < frameSpacing;
    let List<Solid> frames = [];
    for each frameIndex in range(inputs.frameCount) {
      let Length station = (frameIndex + 1) * frameSpacing;
      module SimpleFuselage.library.RingFrame frame;
      frame.positions = fuselage.positions;
      frame.radii = fuselage.radii;
      frame.heights = fuselage.heights;
      frame.station = station;
      frame.depth = frameDepth;
      let Length distance = station - wingStation;
      frame.thickness = (if distance > -frameSpacing then (if distance < frameSpacing then 2 * frameThickness else frameThickness) else frameThickness);
      append frame.solid to frames;
    }

    // Stringers: equal angles around the body, starting at the side (+Y).
    let Angle stringerStep = 360 deg / inputs.stringerCount;
    let List<Solid> stringers = [];
    for each stringerIndex in range(inputs.stringerCount) {
      module SimpleFuselage.library.Stringer stringer;
      stringer.positions = fuselage.positions;
      stringer.radii = fuselage.radii;
      stringer.heights = fuselage.heights;
      stringer.angle = stringerIndex * stringerStep;
      stringer.depth = stringerDepth;
      stringer.width = stringerWidth;
      append stringer.solid to stringers;
    }

    outputs.fuselage.visibility = false;
    outputs.frames.visibility = true;
    outputs.stringers.visibility = true;
  }
}
