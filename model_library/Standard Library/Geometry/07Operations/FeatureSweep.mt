MT FeatureSweep {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Feature sweep (Open CASCADE BRepFeat_MakePipe): the profile swept along the path and added to (operation add) or cut from (cut) the solid. The profile is used where it is drawn: draw it at the start of the path, square to it."; useWhen "Use it to add or cut material by sweeping a closed profile along a curved path, unlike FeatureExtrude which moves it straight."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Curve path required;
    parameter String operation domain ["add", "cut"] default "add";
  }
  steps {
    operation featureSweep;
  }
}
