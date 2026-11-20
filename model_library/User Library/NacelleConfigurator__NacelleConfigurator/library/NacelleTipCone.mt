MT NacelleTipCone {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A closed cone of revolution about an axis parallel to x: a smooth loft through sections from the NoseShape law and a sphere that closes the tip. The base circle is at baseX; the tip lies length further along x in the given direction (+1 downstream, -1 upstream)."; }
  methodSignature {
    input Length baseX source configuration.baseX;
    input Real direction source configuration.direction;
    input Length baseRadius source configuration.baseRadius;
    input Length length source configuration.length;
    input Real bluntness source configuration.bluntness;
    input Integer sections source configuration.sections;
    input Length centerY source configuration.centerY;
    input Length centerZ source configuration.centerZ;
    output Surface surface source algorithm.cone.surface;
    output Solid tip source algorithm.tipSphere.solid;
  }
  configuration {
    parameter Length baseX default 0 m;
    parameter Real direction domain [-1,1] default 1;
    parameter Length baseRadius domain [0.01 m,10 m] default 0.4 m;
    parameter Length length domain [0.02 m,20 m] default 0.8 m;
    parameter Real bluntness domain [0,1] default 0.5;
    parameter Integer sections domain [3,30] default 8;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
  }
  algorithm {
    check inputs.direction * inputs.direction == 1;
    let Length tipX = inputs.baseX + inputs.direction * inputs.length;
    // Sections from near the tip to the base, closer together near the tip (as in the nose).
    let List<Profile> profiles = [];
    for each k in range(1, inputs.sections + 1) {
      let Length s = (1 - cos(k * 90 deg / inputs.sections)) * inputs.length;
      module NoseConfigurator.library.NoseShape law;
      law.s = s / inputs.length * 1 m; law.noseLength = 1 m; law.radius = 1 m;
      law.bluntness = inputs.bluntness; law.droop = 0 m;
      module Geometry.Points.PointXYZ centre;
      module Geometry.Planes.PlaneThroughPointNormal plane;
      module Geometry.Profiles.CircleProfile circle;
      centre.x = algorithm.tipX - inputs.direction * s; centre.y = inputs.centerY; centre.z = inputs.centerZ;
      plane.point = centre.point; plane.nx = 1; plane.ny = 0; plane.nz = 0;
      circle.centerPoint = centre.point; circle.plane = plane.plane; circle.radius = inputs.baseRadius * (law.sectionRadius / 1 m);
      append circle.profile to profiles;
    }
    module Geometry.Operations.SmoothLoftSurface cone;
    cone.profiles = algorithm.profiles;
    // Tip: a sphere through the tip point and the first section circle (see the nose workshop).
    let Length s1 = (1 - cos(90 deg / inputs.sections)) * inputs.length;
    module NoseConfigurator.library.NoseShape first;
    first.s = s1 / inputs.length * 1 m; first.noseLength = 1 m; first.radius = 1 m;
    first.bluntness = inputs.bluntness; first.droop = 0 m;
    let Length r1 = inputs.baseRadius * (first.sectionRadius / 1 m);
    let Real slope = r1 / s1;
    let Length capRadius = s1 * (1 + slope * slope) / 2;
    module Geometry.Points.PointXYZ tipCentre;
    module Geometry.Solids.Sphere tipSphere;
    tipCentre.x = algorithm.tipX - inputs.direction * capRadius; tipCentre.y = inputs.centerY; tipCentre.z = inputs.centerZ;
    tipSphere.center = tipCentre.point; tipSphere.radius = capRadius;
  }
}
