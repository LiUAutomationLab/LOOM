MT HalfSpaceTrim {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The part of a solid on one side of a plane, the side that holds the keep point (Open CASCADE BRepPrimAPI_MakeHalfSpace and a common). Like Trim, but the side is named by a point, not by which way the plane normal points. A keep point on the plane is refused."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Point keep required;
  }
  algorithm {
    operation halfSpaceTrim;
  }
}
