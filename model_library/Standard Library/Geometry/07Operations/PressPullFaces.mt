MT PressPullFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native press pull: moves flat faces along their outward normals by a distance. A positive distance adds material (the faces move out), a negative one removes it. Name the faces with selector (a comma-separated union of: all, planar, curved, cylindrical, top, bottom, vertical, horizontal, normal:+x, normal:-x, normal:+y, normal:-y, normal:+z, normal:-z), with at (points on the model; the face nearest each point within 2% of the solid's size), or both: the selector narrows first. Neighbouring faces extend or shorten to follow. edgeAt (picks on edges) presses those edges into a face: the corner is taken off by the distance, rounded (edgeShape fillet) or flat (chamfer), after any faces named are pulled."; useWhen "Use it to move a flat face along its normal to add or remove material; for tilting faces use DraftFaces."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String selector default "";
    parameter List<Point> at default [];
    parameter Length distance domain [-100 m,100 m] default 5 mm;
    parameter List<Point> edgeAt default [];
    parameter String edgeShape domain ["fillet", "chamfer"] default "fillet";
  }
  algorithm {
    operation pressPull;
  }
}
