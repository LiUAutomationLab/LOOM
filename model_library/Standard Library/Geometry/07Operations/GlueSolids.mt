MT GlueSolids {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Glue (Open CASCADE BRepFeat_Gluer): the tool joined to the target on the flat faces where they touch, as a block or boss set on a face: quicker than a union, and the faces keep their identity. The solids must touch face to face and not overlap."; useWhen "Use it to add a block or boss on a flat face where it touches, keeping face identity."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool required;
  }
  algorithm {
    operation glueSolids;
  }
}
