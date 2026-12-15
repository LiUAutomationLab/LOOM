MT FeatureExtrude {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Feature extrude (Open CASCADE BRepFeat_MakePrism, drafted BRepFeat_MakeDPrism): the profile grown out of (operation add) or cut into (cut) the solid along the plane normal (flip turns it). extent face goes up to a face named by at (flat or curved, on the solid or on target), with the length worked out by Open CASCADE; through cuts or grows through everything; distance goes that far. draft leans the sides inward by an angle (with face or distance)."; useWhen "Use it to add or cut a straight prism from a closed profile along a plane normal, for curved paths use FeatureSweep."; }
  outputs {
    value Solid solid source parameters.solid;
    value ClosedProfile profile source parameters.profile;
    value Plane plane source parameters.plane;
    value String operation source parameters.operation;
    value String extent source parameters.extent;
    value Solid target source parameters.target optional;
    value List<Point> at source parameters.at;
    value Length distance source parameters.distance;
    value Angle draft source parameters.draft;
    value Boolean flip source parameters.flip;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter String operation domain ["add", "cut"] default "add";
    parameter String extent domain ["face", "through", "distance"] default "face";
    parameter Solid target optional;
    parameter List<Point> at default [];
    parameter Length distance domain [0 m,100 m] default 10 mm;
    parameter Angle draft domain [-89 deg,89 deg] default 0 deg;
    parameter Boolean flip default false;
  }
  steps {
    operation featureExtrude;
  }
}
