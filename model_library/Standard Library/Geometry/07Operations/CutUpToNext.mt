MT CutUpToNext {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts a closed profile (lines, arcs, circles, splines, with holes) into a solid from its plane through the next run of material it meets, and stops where that material ends: a cut from the top of a part through its first wall leaves the wall behind it whole. No depth to type. It goes along the plane normal (for the XZ front plane that is -Y); reverse = true cuts the other way. A cut that splits the part keeps every piece as a multi-body part. For a cut through everything use Cut through all; to stop on a chosen face use Cut to face. Feature scope: scopeAt (a click on each body) cuts only those bodies of a multi-body part and leaves the others as they are; empty cuts every body."; useWhen "Use it to cut a profile from a solid's surface until it hits the next material, stopping where that material ends."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Boolean reverse default false;
    parameter List<Point> scopeAt default [];
  }
  algorithm {
    operation cutUpToNext;
  }
}
