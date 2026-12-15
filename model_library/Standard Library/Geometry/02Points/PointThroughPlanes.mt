MT PointThroughPlanes {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The one point three planes share: a corner of three faces, a datum point. Planes that do not meet in a single point (two parallel, or all sharing a line) are refused."; useWhen "Use it to find the exact corner where three specific planes intersect, such as defining a datum point from three reference planes."; }
  outputs {
    output Point point;
  }
  parameters {
    parameter Plane planeA required;
    parameter Plane planeB required;
    parameter Plane planeC required;
  }
  steps {
    operation pointThroughPlanes;
  }
}
