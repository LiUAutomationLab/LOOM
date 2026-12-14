MT MyFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "A simple fuselage: four round sections from three lists, a lofted skin and one solid."; }
  methodSignature {
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Length noseLength source configuration.noseLength;
    value Length tailLength source configuration.tailLength;
    value Length tailRadius source configuration.tailRadius;
    value Length tailUpsweep source configuration.tailUpsweep;
    output Solid solid source algorithm.volume.solid;
    output Surface skin source algorithm.skin.surface;
    output List<Profile> sections source algorithm.sections;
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

    // The four sections, nose first: where each is along X, its radius,
    // and the height of its centre.
    let List<Length> positions = [0 m, inputs.noseLength, inputs.length - inputs.tailLength, inputs.length];
    let List<Length> radii = [noseRadius, inputs.radius, inputs.radius, inputs.tailRadius];
    let List<Length> heights = [0 m, 0 m, 0 m, inputs.tailUpsweep];

    // Each section: a centre, the plane across X through it, and a circle.
    let List<Profile> sections = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ centre;
      centre.x = positions[i];
      centre.z = heights[i];
      module Geometry.Planes.PlaneThroughPointNormal plane;
      plane.point = centre.point;
      plane.nx = 1;
      plane.ny = 0;
      plane.nz = 0;

      module Geometry.Profiles.CircleProfile ring;
      ring.centerPoint = centre.point;
      ring.plane = plane.plane;
      ring.radius = radii[i];

      append ring.profile to sections;
    }

    // Skin: an open surface through the sections, nose to tail.
    module Geometry.Surfaces.LoftSurface skin;
    skin.profiles = sections;

    // Solid: the same sections, filled and closed at both ends.
    module Geometry.Solids.LoftSolid volume;
    volume.profiles = sections;
  }
}
