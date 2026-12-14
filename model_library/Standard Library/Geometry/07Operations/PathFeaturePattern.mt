MT PathFeaturePattern {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Pattern of a feature along a path: copies of a feature (a cut, a hole, a boss: the result of the feature) made again along an open path on the feature's own body, the feature itself the first. count copies spread over the whole path (spacing 0) or spacing apart along it; orientation follow turns each copy with the path, identical only slides it; flip lays them from the path's other end. The feature is taken to sit at the start of the path."; useWhen "Use it to repeat a cut, hole, or boss along a curved path on the same body."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid feature required;
    parameter Curve path required;
    parameter Integer count domain [1,512] default 4;
    parameter Length spacing domain [0 m,10000 m] default 0 m;
    parameter String orientation domain ["follow", "identical"] default "follow";
    parameter Boolean flip default false;
  }
  algorithm {
    operation pathFeaturePattern;
  }
}
