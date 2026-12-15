MT SurfaceFinish {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The surface finish asked for on chosen faces of a part, such as Ra 0.8 on a bearing seat. The symbol is shown on the model and put on the drawing. The shape stays as it was."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String roughness default "Ra 1.6";
    parameter String process default "";
    parameter String removal domain ["any", "required", "not allowed"] default "any";
  }
  steps {
    operation surfaceFinish;
  }
}
