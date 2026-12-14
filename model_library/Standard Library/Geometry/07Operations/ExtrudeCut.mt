MT ExtrudeCut {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts the shape of a closed profile (lines, arcs, circles, splines, with holes) into a solid to a depth: the sketch is pushed into the material along the profile plane's normal by distance (XY: +Z, XZ front plane: -Y, YZ: +X); reverse = true, or a negative distance, goes the other way; direction both ways cuts that distance each way. A cut that splits the part keeps every piece as a multi-body part. For a cut that goes all the way through, use Cut through all; to stop at the next face, Cut up to next. Feature scope: scopeAt (a click on each body) cuts only those bodies of a multi-body part and leaves the others as they are; empty cuts every body."; useWhen "Use it to cut a closed profile into a solid to a specific depth you type in."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length distance domain [-1000 m,1000 m] default 10 mm;
    parameter String direction domain ["one way", "both ways"] default "one way";
    parameter Boolean reverse default false;
    parameter List<Point> scopeAt default [];
  }
  algorithm {
    operation extrudeCut;
  }
}
