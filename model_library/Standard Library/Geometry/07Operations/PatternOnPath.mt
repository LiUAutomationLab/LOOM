MT PatternOnPath {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Pattern on a path: count copies of a solid along an open path (a polyline, or a smooth curve through points), built from PlaceOnPath. The solid is taken to sit at the start of the path; the first copy is the original. With spacing 0 the copies are spread evenly over the whole path, otherwise they are that far apart along it. Orientation follow turns each copy to follow the path, identical only slides it. Use it for ribs at stations along a spar, fasteners along an edge, rungs along a rail. flip lays the copies from the path's other end (the solid taken to sit there). To pattern a feature (a cut, a hole) on its body use Path feature pattern."; useWhen "Place copies of a solid along a curve; for a feature like a hole use PathFeaturePattern."; }
  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter Solid solid required;
    parameter Curve path required;
    parameter Integer count domain [1,512] default 4;
    parameter Length spacing domain [0 m,10000 m] default 0 m;
    parameter String orientation domain ["follow", "identical"] default "follow";
    parameter Boolean flip default false;
  }
  algorithm {
    let List<Solid> solids = [];
    for each i in range(inputs.count) {
      module Geometry.Operations.PlaceOnPath copy;
      copy.solid = inputs.solid;
      copy.path = inputs.path;
      copy.index = i;
      copy.count = inputs.count;
      copy.spacing = inputs.spacing;
      copy.orientation = inputs.orientation;
      copy.flip = inputs.flip;
      append copy.solid to solids;
    }
  }
}
