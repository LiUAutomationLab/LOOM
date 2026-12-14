MT MyFuselageWithFrames {
  descriptor { usage Template; }
  naturalLanguage { summary "My fuselage with hollow ring frames from the nose to the tail, at equal gaps. A for each loop makes one RingFrame per station; the two frames next to the wing station are twice as thick."; }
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
    module FuselageTutorial.MyFuselage fuselage;
    fuselage.length = inputs.length;
    fuselage.radius = inputs.radius;
    fuselage.noseLength = inputs.noseLength;
    fuselage.tailLength = inputs.tailLength;
    fuselage.tailRadius = inputs.tailRadius;
    fuselage.tailUpsweep = inputs.tailUpsweep;

    // Equal gaps from the nose to the tail. A frame may be twice as thick,
    // and its bore reaches twice as far again, so leave room for that.
    let Length frameSpacing = inputs.length / (inputs.frameCount + 1);
    check 4 * inputs.frameThickness < frameSpacing;
    let Length wingStation = inputs.length * 0.45;

    let List<Solid> frames = [];
    let List<Length> stations = [];
    for each frameIndex in range(inputs.frameCount) {
      let Length station = (frameIndex + 1) * frameSpacing;
      let Length distance = station - wingStation;

      module FuselageTutorial.RingFrame frame;
      frame.positions = fuselage.positions;
      frame.radii = fuselage.radii;
      frame.heights = fuselage.heights;
      frame.station = station;
      frame.depth = inputs.frameDepth;
      // The two frames closest to the wing carry it: twice as thick.
      frame.thickness = (if distance > -frameSpacing then (if distance < frameSpacing then 2 * inputs.frameThickness else inputs.frameThickness) else inputs.frameThickness);

      append frame.solid to frames;
      append station to stations;
    }
  }
}
