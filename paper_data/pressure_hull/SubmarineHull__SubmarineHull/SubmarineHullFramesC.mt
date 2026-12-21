MT SubmarineHullFramesC {
  descriptor { usage Template; }
  naturalLanguage { summary "Conceptual pressure hull assembled from reused classes: a sectioned body with a submarine station law, ring frames sliced from the hull at each station with a circular hole at 94 % of the local radius, longitudinal stiffeners and watertight bulkheads."; }
  methodSignature {
    input Length length source configuration.length;
    input Length diameter source configuration.diameter;
    input Length framePitch source configuration.framePitch;
    input Length frameThickness source configuration.frameThickness;
    output Solid hull source algorithm.hull.solid;
    output List<Solid> frames source algorithm.frames;
    output List<Solid> stiffeners source algorithm.stiffeners.solids;
    output List<Solid> bulkheads source algorithm.bulkheads;
  }
  configuration {
    parameter Length length domain [20 m, 120 m] default 60 m;
    parameter Length diameter domain [3 m, 12 m] default 7 m;
    parameter Length framePitch domain [0.3 m, 5 m] default 1.5 m;
    parameter Length frameThickness domain [0.005 m, 0.1 m] default 0.04 m;
  }
  algorithm {
    module SubmarineHull.library.PressureHull hull;
    hull.length = inputs.length; hull.width = inputs.diameter; hull.height = inputs.diameter;
    let List<Solid> frames = [];
    for each i in range(64) {
      let Length x = 0.12 * inputs.length + (i + 0.5) * inputs.framePitch;
      if x < 0.80 * inputs.length {
        let PlanarFrame station = {origin: {coordinates: [x, 0 m, 0 m]}, heading: -90 deg};
        module Geometry.Solids.SliceAtPlanarFrame slab;
        slab.solid = hull.solid; slab.frame = station; slab.thickness = inputs.frameThickness;
        module Geometry.Solids.SolidBounds bounds;
        bounds.solid = slab.solid;
        module Geometry.Solids.CircularHoleAtFrame ring;
        ring.solid = slab.solid; ring.frame = station; ring.depth = 1 m;
        ring.radius = 0.94 * (bounds.maximum.coordinates[2] - bounds.minimum.coordinates[2]) / 2;
        append ring.solid to frames;
      }
    }
    module AircraftConfiguratorV2.library.Structure.FuselageStringers stiffeners;
    stiffeners.paths = hull.stringerPaths; stiffeners.trimEnds = false; stiffeners.envelopes = [hull.solid];
    let List<Solid> bulkheads = [];
    for each f in [0.12, 0.45, 0.80] {
      module Geometry.Points.PointXYZ front;
      front.x = f * inputs.length; front.y = 0 m; front.z = 0 m;
      module Geometry.Points.PointXYZ back;
      back.x = f * inputs.length + 0.06 m; back.y = 0 m; back.z = 0 m;
      module Geometry.Planes.PlaneThroughPointNormal firstPlane;
      firstPlane.point = front.point; firstPlane.nx = 1; firstPlane.ny = 0; firstPlane.nz = 0;
      module Geometry.Planes.PlaneThroughPointNormal secondPlane;
      secondPlane.point = back.point; secondPlane.nx = -1; secondPlane.ny = 0; secondPlane.nz = 0;
      module Geometry.Solids.SolidBetweenPlanes plate;
      plate.solid = hull.innerSolid; plate.firstPlane = firstPlane.plane; plate.secondPlane = secondPlane.plane;
      append plate.solid to bulkheads;
    }
  }
}
