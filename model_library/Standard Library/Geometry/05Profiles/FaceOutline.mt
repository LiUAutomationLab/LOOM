MT FaceOutline {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The outline of a flat face of a solid as a closed profile on the face's plane, holes and all, as Create Sketch's project edges brings the face outline in: at picks the face. Extrude it, cut with it, offset or pattern it at once, or sketch on plane (the face's plane, its normal out of the solid). Its curves are the face's own: arcs stay arcs and circles circles. The profile follows the face when the part changes; a sketch drawn on a plane of numbers (Plane on face) stays put instead."; useWhen "Use it to extract the closed boundary of a specific flat face from an existing solid, including any holes."; }
  outputs {
    output ClosedProfile profile;
    output Plane plane;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  steps {
    operation faceOutline;
  }
}
