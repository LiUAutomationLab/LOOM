MT RouteStations {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Stations along a route at a pitch, as a list of points: count points, the first at start and the others pitch apart. Each point carries the direction a branch or clip leaves in (see Route station). Feed the list to Fastener series to put a clip or hanger at every station: one module for fifty supports."; useWhen "Use it to get a list of points at a fixed pitch along a route, for example to place multiple branches."; }
  methodSignature {
    values configuration;
    output List<Point> points source algorithm.points;
  }
  configuration {
    parameter Curve route required;
    parameter Length start domain [0 m,100 m] default 0.1 m;
    parameter Length pitch domain [0.001 m,100 m] default 0.5 m;
    parameter Integer count domain [1,512] default 3;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    let List<Point> points = [];
    for each i in range(0, inputs.count) {
      module Geometry.Pipes.RouteStation spot;
      spot.route = inputs.route; spot.distance = inputs.start + inputs.pitch * i; spot.angle = inputs.angle;
      append spot.point to points;
    }
  }
}
