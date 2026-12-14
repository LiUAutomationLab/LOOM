MT DraftFaces {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native draft: tilts faces by an angle about their line of contact with a neutral plane, so a part can leave a mould. The pull direction is the neutral plane's normal. Name the faces with selector (a comma-separated union of: all, planar, curved, cylindrical, top, bottom, vertical, horizontal, normal:+x, normal:-x, normal:+y, normal:-y, normal:+z, normal:-z), with at (points on the model; the face nearest each point within 2% of the solid's size), or both. Faces must be flat or conical and must not lie in the neutral plane. The sign of the angle sets which way the faces lean. pull, a direction [x, y, z], is the way the part leaves the mould when it is not the neutral plane normal; neutralAt, a point on a flat face of the solid, makes that face the neutral element (the plane is then not used). angles (one per face picked in at, in the same order) gives each face its own angle. partingAt (one point per face, on a straight edge of it) makes a parting-line draft: each face turns about that edge, which stays where it is, instead of about the neutral plane (the pull direction is still the neutral plane's normal, or pull). Both empty: one angle about the neutral plane. partingMode step makes a step draft: each face turns about the plane square to the pull through its parting point instead of about the parting edge, so a face whose parting edge slopes keeps a true draft to the pull and the steps between faces stay square to it; edge (the default) turns each face about its parting edge."; useWhen "Tilt faces by an angle about their contact with a neutral plane so a part can leave a mould."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String selector default "";
    parameter List<Point> at default [];
    parameter Angle angle domain [-89 deg,89 deg] default 3 deg;
    parameter Plane neutral required;
    parameter List<Real> pull default [];
    parameter List<Point> neutralAt default [];
    parameter List<Angle> angles default [];
    parameter List<Point> partingAt default [];
    parameter String partingMode domain ["edge", "step"] default "edge";
  }
  algorithm {
    operation draftFaces;
  }
}
