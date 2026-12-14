MT ClosedPolygonProfile {
  descriptor {
    version "0.10"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Close an ordered straight-edge polygon; native validation requires a simple planar boundary. Supply each vertex once."; useWhen "Use it to define a closed boundary from a list of straight-line points, for curved edges use ClosedProfile."; }
  methodSignature {
    value List<Point> points source configuration.points;
    output ClosedProfile profile;
  }
  configuration { parameter List<Point> points required; }
  algorithm {
    operation closedPolygonProfile;
  }
}
