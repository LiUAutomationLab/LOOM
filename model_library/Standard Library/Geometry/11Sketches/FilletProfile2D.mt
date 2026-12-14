MT FilletProfile2D {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Every sharp corner of a closed profile rounded with an arc of the radius (Open CASCADE ChFi2d fillet: works between lines, arcs and splines alike); corners that already meet smoothly are left as they are."; useWhen "Round the sharp corners of a closed 2D profile with a constant radius; for straight cuts use ChamferProfile2D."; }
  methodSignature {
    values configuration;
    output ClosedProfile profile;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Length radius domain [0.000001 m,10 m] default 2 mm;
  }
  algorithm {
    operation filletProfile2d;
  }
}
