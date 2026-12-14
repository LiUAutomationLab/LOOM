MT RouteStation {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The point a distance along a route (a Curve from Pipe route, or a polyline), measured along its straights. point carries the direction a branch leaves in: across the route, turned round it by angle (0 is the way up, or along x for a route that runs vertically). header is the same point carrying the route's own direction there. Use point to start a branch route or place a clip, and Pipe branch to put a tee there. A station beyond the end of the route is refused with its length."; useWhen "Use it to find the exact point and header location at a specific distance along a pipe route."; }
  methodSignature {
    values configuration;
    output Point point;
    output Point header;
  }
  configuration {
    parameter Curve route required;
    parameter Length distance domain [0 m,100 m] default 0.5 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation routeStation;
  }
}
