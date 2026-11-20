MT FrameStations {
  descriptor { usage Template; }
  naturalLanguage { summary "Evenly spaced interior frames between two origins with the same heading. The endpoints are excluded, so count zero gives an empty list."; }
  methodSignature {
    input PlanarFrame first source configuration.first;
    input PlanarFrame last source configuration.last;
    input Integer count source configuration.count;
    output List<PlanarFrame> frames source algorithm.frames;
  }
  configuration {
    parameter PlanarFrame first required;
    parameter PlanarFrame last required;
    parameter Integer count domain [0, 40] default 5;
  }
  algorithm {
    check inputs.first.heading == inputs.last.heading;
    let List<PlanarFrame> frames = [];
    for each i in range(inputs.count) {
      let Real fraction = (i + 1) / (inputs.count + 1);
      module Geometry.Points.PointOffset origin;
      origin.referencePoint = inputs.first.origin;
      origin.dx = fraction * (inputs.last.origin.coordinates[0] - inputs.first.origin.coordinates[0]);
      origin.dy = fraction * (inputs.last.origin.coordinates[1] - inputs.first.origin.coordinates[1]);
      origin.dz = fraction * (inputs.last.origin.coordinates[2] - inputs.first.origin.coordinates[2]);
      append {origin: origin.point, heading: inputs.first.heading} to frames;
    }
  }
}
