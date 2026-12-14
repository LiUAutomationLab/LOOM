MT CutToFace {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts a closed profile into a solid from the profile plane up to a face of that solid, flat or curved: a pocket that stops exactly on a face. at is a point on the stop face (pick it in the 3D view). The face must cross the whole profile, or an error says so. offset cuts past the face (positive) or stops short of it (negative): the face moved that far along the cut. Feature scope: scopeAt (a click on each body) cuts only those bodies of a multi-body part and leaves the others as they are; empty cuts every body. offsetMode translate (the default) slides the face along the extrusion by offset; offset makes a true offset of the face along its own normals, so a curved face keeps the same gap everywhere. flipOffset turns the offset the other way (Reverse offset)."; useWhen "Use it to cut a profile from a plane until it stops exactly on a specific face, flat or curved."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter List<Point> at required;
    parameter Length offset domain [-1000 m,1000 m] default 0 mm;
    parameter List<Point> scopeAt default [];
    parameter String offsetMode domain ["translate", "offset"] default "translate";
    parameter Boolean flipOffset default false;
  }
  algorithm {
    operation cutToFace;
  }
}
