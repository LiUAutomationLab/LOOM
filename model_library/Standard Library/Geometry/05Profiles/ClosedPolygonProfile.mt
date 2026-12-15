MT ClosedPolygonProfile {
  descriptor {
    version "0.10"; usage Template;  implementation Primitive;
  }
  about { summary "Close an ordered straight-edge polygon; native validation requires a simple planar boundary. Supply each vertex once."; useWhen "Use it to define a closed boundary from a list of straight-line points, for curved edges use ClosedProfile."; }
  outputs {
    value List<Point> points source parameters.points;
    output ClosedProfile profile;
  }
  parameters { parameter List<Point> points required; }
  steps {
    operation closedPolygonProfile;
  }
}
