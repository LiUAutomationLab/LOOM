MT ClosedPolygonProfile {
  descriptor {
    version "0.10"; usage Template;  implementation Primitive;
  }
  about { summary "Close an ordered straight-edge polygon; native validation requires a simple planar boundary. Supply each vertex once. cornerRadius (0: sharp) rounds every corner with a true arc; cornerSegments is how many straight pieces stand for it where a tool needs straight sides (a lofted bend)."; useWhen "Use it to define a closed boundary from a list of straight-line points, for curved edges use ClosedProfile."; }
  outputs {
    value List<Point> points source parameters.points;
    output ClosedProfile profile;
  }
  parameters {
    parameter List<Point> points required;
    parameter Length cornerRadius domain [0 m,50 m] default 0 m;
    parameter Integer cornerSegments domain [1,30] default 8;
  }
  steps {
    operation closedPolygonProfile;
  }
}
