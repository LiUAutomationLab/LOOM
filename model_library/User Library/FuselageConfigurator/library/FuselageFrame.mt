MT FuselageFrame {
  descriptor { version "0.3"; usage Template; }
  naturalLanguage { summary "One fuselage frame at a station: a flat ring plate (the FuselageRing template), a cabin floor beam at height floorZ, and stanchions from the beam down to the lower frame, evenly spaced across the beam. The ring is centred at (station, 0, centerZ), so a tapering, drooping nose can reuse it; floorZ is an absolute height."; }
  methodSignature {
    value Length station source configuration.station;
    value Length radius source configuration.radius;
    value Length centerZ source configuration.centerZ;
    value Length frameDepth source configuration.frameDepth;
    value Length frameThickness source configuration.frameThickness;
    value Integer segments source configuration.segments;
    value Length floorZ source configuration.floorZ;
    value Length beamRadius source configuration.beamRadius;
    value Integer stanchionCount source configuration.stanchionCount;
    value Length stanchionRadius source configuration.stanchionRadius;
    output Solid upperPlate source algorithm.ring.upperPlate;
    output Solid lowerPlate source algorithm.ring.lowerPlate;
    output Solid floorBeam source algorithm.beam.solid;
    output List<Solid> stanchions source algorithm.stanchions;
  }
  configuration {
    parameter Length station default 0 m;
    parameter Length radius domain [0.2 m,10 m] default 1.5 m;
    parameter Length centerZ default 0 m;
    parameter Length frameDepth domain [0.01 m,1 m] default 0.1 m;
    parameter Length frameThickness domain [0.002 m,0.2 m] default 0.03 m;
    parameter Integer segments domain [4,63] default 16;
    parameter Length floorZ default -0.5 m;
    parameter Length beamRadius domain [0.005 m,0.3 m] default 0.04 m;
    parameter Integer stanchionCount domain [0,8] default 2;
    parameter Length stanchionRadius domain [0.003 m,0.2 m] default 0.02 m;
  }
  algorithm {
    let Length innerRadius = inputs.radius - inputs.frameDepth;
    check inputs.floorZ < inputs.centerZ;
    check inputs.centerZ - inputs.floorZ < innerRadius;
    // Ring plate: the FuselageRing template, a flat ring in two half-ring solids.
    module FuselageConfigurator.library.FuselageRing ring;
    ring.station = inputs.station; ring.centerZ = inputs.centerZ;
    ring.radius = inputs.radius; ring.frameDepth = inputs.frameDepth;
    ring.frameThickness = inputs.frameThickness; ring.segments = inputs.segments;
    // Floor beam: a chord of the inner circle at height floorZ. Half width = innerRadius * sqrt(1 - ((floorZ - centerZ) / innerRadius)^2).
    let Real floorRatio = (inputs.floorZ - inputs.centerZ) / innerRadius;
    module Collections.Math.SquareRootReal beamHalf;
    beamHalf.value = 1 - floorRatio * floorRatio;
    let Length halfWidth = innerRadius * beamHalf.root;
    module Geometry.Points.PointXYZ beamLeft;
    module Geometry.Points.PointXYZ beamRight;
    module Geometry.Curves.TwoPointLine beamAxis;
    module Geometry.Solids.Cylinder beam;
    beamLeft.x = inputs.station; beamLeft.y = -halfWidth; beamLeft.z = inputs.floorZ;
    beamRight.x = inputs.station; beamRight.y = halfWidth; beamRight.z = inputs.floorZ;
    beamAxis.startPoint = beamLeft.point; beamAxis.endPoint = beamRight.point;
    beam.axis = beamAxis.line; beam.radius = inputs.beamRadius;
    // Stanchions: evenly spaced across the beam, each down to the inner edge of the lower frame.
    let List<Solid> stanchions = [];
    for each k in range(inputs.stanchionCount) {
      let Length y = halfWidth * ((2 * k + 2) / (inputs.stanchionCount + 1) - 1);
      let Real yRatio = y / innerRadius;
      module Collections.Math.SquareRootReal footDepth;
      footDepth.value = 1 - yRatio * yRatio;
      module Geometry.Points.PointXYZ top;
      module Geometry.Points.PointXYZ foot;
      module Geometry.Curves.TwoPointLine postAxis;
      module Geometry.Solids.Cylinder post;
      top.x = inputs.station; top.y = y; top.z = inputs.floorZ;
      foot.x = inputs.station; foot.y = y; foot.z = inputs.centerZ - innerRadius * footDepth.root;
      postAxis.startPoint = top.point; postAxis.endPoint = foot.point;
      post.axis = postAxis.line; post.radius = inputs.stanchionRadius;
      append post.solid to stanchions;
    }
  }
}
