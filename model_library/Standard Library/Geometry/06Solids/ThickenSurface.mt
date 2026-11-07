MT ThickenSurface {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Native solid made by giving explicitly supplied open faces a wall of thickness, grown towards towardPoint. The faces must join into one connected sheet (neighbouring faces share their edges exactly). The wall is measured along the surface normal. Rejected when towardPoint lies on different sides of different faces, or when the offset fails, for example at a sharp fold or where the thickness exceeds a radius of curvature."; }
  methodSignature {
    input List<Surface> surfaces source configuration.surfaces;
    input Length thickness source configuration.thickness;
    input Point towardPoint cardinality [1, 1];
    output Solid solid;
  }
  configuration {
    parameter List<Surface> surfaces required;
    parameter Length thickness domain [0.000001 m, 100 m] default 0.01 m;
  }
  algorithm {
    operation thickenSurface;
    arguments {
      surfaces = inputs.surfaces;
      thickness = inputs.thickness;
      towardPoint = inputs.towardPoint;
    }
  }
}
