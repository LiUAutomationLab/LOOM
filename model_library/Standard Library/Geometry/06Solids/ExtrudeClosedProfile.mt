MT ExtrudeClosedProfile {
  descriptor {
    version "0.10"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Native capped extrusion of a planar straight-edge ClosedProfile along the supplied plane normal. Negative distance reverses extrusion."; }
  methodSignature {
    input ClosedProfile profile source configuration.profile;
    input Plane plane source configuration.plane;
    input Length distance source configuration.distance;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length distance domain [-1000 m,1000 m] default 1 m;
  }
  algorithm {
    operation extrudeClosedProfile;
    arguments { profile = inputs.profile; plane = inputs.plane; distance = inputs.distance; }
  }
}
