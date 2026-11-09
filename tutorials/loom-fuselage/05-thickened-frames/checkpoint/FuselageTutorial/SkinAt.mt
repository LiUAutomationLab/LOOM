MT SkinAt {
  descriptor { usage Template; }
  naturalLanguage { summary "The radius and centre height of the fuselage section at any station, read from MyFuselage's section lists. Between two neighbouring sections the ruled skin changes both linearly, so a straight-line interpolation is exact."; }
  methodSignature {
    input List<Length> positions source configuration.positions;
    input List<Length> radii source configuration.radii;
    input List<Length> heights source configuration.heights;
    input Length station source configuration.station;
    output Length radius source algorithm.radius;
    output Length height source algorithm.height;
    output Point skinTop source algorithm.marker.point;
    output Curve topLine source algorithm.topLine.curve;
  }
  configuration {
    parameter List<Length> positions default [0 m, 2.5 m, 8 m, 12 m];
    parameter List<Length> radii default [0.25 m, 1 m, 1 m, 0.2 m];
    parameter List<Length> heights default [0 m, 0 m, 0 m, 0.6 m];
    parameter Length station default 6 m;
  }
  algorithm {
    let Integer last = count(inputs.positions) - 1;
    check inputs.station >= inputs.positions[0];
    check inputs.station <= inputs.positions[last];

    // Which segment holds the station: count the inner sections before it.
    let List<Integer> passed = [];
    for each i in range(last - 1) {
      if inputs.positions[i + 1] < inputs.station {
        append i to passed;
      }
    }
    let Integer segment = count(passed);

    // How far along that segment, from 0 at its start to 1 at its end.
    let Real fraction = (inputs.station - inputs.positions[segment]) / (inputs.positions[segment + 1] - inputs.positions[segment]);
    let Length radius = inputs.radii[segment] + fraction * (inputs.radii[segment + 1] - inputs.radii[segment]);
    let Length height = inputs.heights[segment] + fraction * (inputs.heights[segment + 1] - inputs.heights[segment]);

    // Only for the 3D view: the top line of the skin through the sections,
    // and a marker on it where SkinAt looked.
    let List<Point> tops = [];
    for each i in range(last + 1) {
      module Geometry.Points.PointXYZ top;
      top.x = inputs.positions[i];
      top.y = 0 m;
      top.z = inputs.heights[i] + inputs.radii[i];
      append top.point to tops;
    }
    module Geometry.Curves.Polyline topLine;
    topLine.points = tops;
    module Geometry.Points.PointXYZ marker;
    marker.x = inputs.station;
    marker.y = 0 m;
    marker.z = height + radius;
  }
}
