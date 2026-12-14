MT FaceOutline {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The outline of a flat face of a solid as a closed profile on the face's plane, holes and all, as Create Sketch's project edges brings the face outline in: at picks the face. Extrude it, cut with it, offset or pattern it at once, or sketch on plane (the face's plane, its normal out of the solid). Curved edges are followed by short straight pieces. The profile follows the face when the part changes; a sketch drawn on a plane of numbers (Plane on face) stays put instead."; useWhen "Use it to extract the closed boundary of a specific flat face from an existing solid, including any holes."; }
  methodSignature {
    values configuration;
    output ClosedProfile profile;
    output Plane plane;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  algorithm {
    operation faceOutline;
  }
}
