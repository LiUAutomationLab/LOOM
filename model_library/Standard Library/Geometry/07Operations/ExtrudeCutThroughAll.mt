MT ExtrudeCutThroughAll {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts the shape of a closed profile out of a solid all the way through it, so there is no distance to type: the cut is as long as the solid needs. direction chooses forward (along the profile plane's normal), backward, or both ways from the plane. Refused when the solid is not on the chosen side of the plane. Feature scope: scopeAt (a click on each body) cuts only those bodies of a multi-body part and leaves the others as they are; empty cuts every body."; useWhen "Use it to cut a profile through the entire solid when the depth is unknown or varies."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter String direction domain ["forward", "backward", "both"] default "both";
    parameter List<Point> scopeAt default [];
  }
  algorithm {
    operation extrudeCutThroughAll;
  }
}
