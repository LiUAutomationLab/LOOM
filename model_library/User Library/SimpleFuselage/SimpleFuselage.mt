MT SimpleFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "A simple fuselage made of four round sections (nose, cabin front, cabin aft, tail), all defined in this file. Each section is two exact half circles. Ruled skins join neighbouring sections; two planar caps close the nose and the tail; ClosedSurfaceSolid sews the faces into one native solid, as in SplineWing."; }
  methodSignature {
    input Length length source configuration.length;
    input Length radius source configuration.radius;
    input Length noseLength source configuration.noseLength;
    input Length tailLength source configuration.tailLength;
    input Length tailRadius source configuration.tailRadius;
    input Length tailUpsweep source configuration.tailUpsweep;
    output Solid solid source algorithm.volume.solid;
    output List<Surface> skin source algorithm.skin;
    output List<SplineCurve> sections source algorithm.sections.items;
    output List<Length> positions source algorithm.positions;
    output List<Length> radii source algorithm.radii;
    output List<Length> heights source algorithm.heights;
  }
  configuration {
    parameter Length length domain [1 m, 100 m] default 12 m;
    parameter Length radius domain [0.1 m, 10 m] default 1 m;
    parameter Length noseLength domain [0.1 m, 50 m] default 2.5 m;
    parameter Length tailLength domain [0.1 m, 50 m] default 4 m;
    parameter Length tailRadius domain [0.01 m, 10 m] default 0.2 m;
    parameter Length tailUpsweep domain [-5 m, 5 m] default 0.6 m;
  }
  algorithm {
    // The cabin needs some length left between the nose and the tail.
    check inputs.noseLength + inputs.tailLength < inputs.length;
    let Length noseRadius = 0.25 * inputs.radius;

    // The four sections, nose first. Each list has one value per section:
    // where it is along X, how big it is, and how high its centre sits.
    let List<Length> positions = [0 m, inputs.noseLength, inputs.length - inputs.tailLength, inputs.length];
    let List<Length> radii = [noseRadius, inputs.radius, inputs.radius, inputs.tailRadius];
    let List<Length> heights = [0 m, 0 m, 0 m, inputs.tailUpsweep];

    // A round section is two exact half circles (ArcCurve) around the
    // section centre, in the plane across X: both start at the left side
    // (180 deg) and end at the right side, one over the top (to 0 deg) and
    // one under the bottom (to 360 deg).
    let List<SplineCurve> uppers = [];
    let List<SplineCurve> lowers = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ centre;
      centre.x = positions[i];
      centre.z = heights[i];
      module Geometry.Planes.PlaneThroughPointNormal plane;
      plane.point = centre.point;
      plane.nx = 1;
      plane.ny = 0;
      plane.nz = 0;

      module Geometry.Curves.ArcCurve upper;
      upper.centerPoint = centre.point;
      upper.plane = plane.plane;
      upper.radius = radii[i];
      upper.startAngle = 180 deg;
      upper.endAngle = 0 deg;
      module Geometry.Curves.ArcCurve lower;
      lower.centerPoint = centre.point;
      lower.plane = plane.plane;
      lower.radius = radii[i];
      lower.startAngle = 180 deg;
      lower.endAngle = 360 deg;

      append upper.arc to uppers;
      append lower.arc to lowers;
    }

    // Skins: one upper and one lower ruled face between each pair of
    // neighbouring sections (nose-cabin, cabin, cabin-tail).
    let List<Surface> skin = [];
    for each i in range(3) {
      module Geometry.Surfaces.RuledSplineSurface top;
      top.first = uppers[i];
      top.second = uppers[i + 1];
      module Geometry.Surfaces.RuledSplineSurface bottom;
      bottom.first = lowers[i];
      bottom.second = lowers[i + 1];
      append top.surface to skin;
      append bottom.surface to skin;
    }

    // Caps: both arcs run left to right, so one is reversed to close
    // each section into a loop. Nose and tail face opposite ways.
    module Geometry.Surfaces.PlanarSplineFace noseCap;
    noseCap.boundaryCurves = [uppers[0], lowers[0]];
    noseCap.reversed = [false, true];
    module Geometry.Surfaces.PlanarSplineFace tailCap;
    tailCap.boundaryCurves = [uppers[3], lowers[3]];
    tailCap.reversed = [true, false];
    append noseCap.surface to skin;
    append tailCap.surface to skin;

    module Geometry.Solids.ClosedSurfaceSolid volume;
    volume.surfaces = skin;

    module Collections.Lists.Flatten<SplineCurve> sections;
    sections.rows = [uppers, lowers];
    outputs.skin.visibility = false;
    outputs.sections.visibility = false;
  }
}
