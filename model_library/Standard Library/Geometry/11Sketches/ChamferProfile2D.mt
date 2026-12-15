MT ChamferProfile2D {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Every sharp corner of a closed profile cut back the same distance along both edges (Open CASCADE ChFi2d chamfer)."; useWhen "Use it to cut sharp corners of a closed profile back by a fixed distance; for rounded corners use FilletProfile2D."; }
  outputs {
    output ClosedProfile profile;
  }
  parameters {
    parameter ClosedProfile profile required;
    parameter Length distance domain [0.000001 m,10 m] default 1 mm;
  }
  steps {
    operation chamferProfile2d;
  }
}
