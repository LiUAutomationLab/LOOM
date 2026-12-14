MT FeatureExtrude {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Feature extrude (Open CASCADE BRepFeat_MakePrism, drafted BRepFeat_MakeDPrism): the profile grown out of (operation add) or cut into (cut) the solid along the plane normal (reverse turns it). extent face goes up to a face named by at (flat or curved, on the solid or on target), with the length worked out by Open CASCADE; through cuts or grows through everything; distance goes that far. draft leans the sides inward by an angle (with face or distance)."; useWhen "Use it to add or cut a straight prism from a closed profile along a plane normal, for curved paths use FeatureSweep."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value ClosedProfile profile source configuration.profile;
    value Plane plane source configuration.plane;
    value String operation source configuration.operation;
    value String extent source configuration.extent;
    value Solid target source configuration.target optional;
    value List<Point> at source configuration.at;
    value Length distance source configuration.distance;
    value Angle draft source configuration.draft;
    value Boolean reverse source configuration.reverse;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter String operation domain ["add", "cut"] default "add";
    parameter String extent domain ["face", "through", "distance"] default "face";
    parameter Solid target optional;
    parameter List<Point> at default [];
    parameter Length distance domain [0 m,100 m] default 10 mm;
    parameter Angle draft domain [-89 deg,89 deg] default 0 deg;
    parameter Boolean reverse default false;
  }
  algorithm {
    operation featureExtrude;
  }
}
