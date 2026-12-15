MT TrimExtendMember {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Take a structural member's end exactly to a plane: run it on until it reaches the plane (extend) or cut it back (trim), square or at the plane's angle. end is start, end or nearest (the end closer to the plane). The cut list's length and end cut update. Cuts a corner join already made at that end stay, so use it on a member with corner none or on its free end. body, in place of plane, is another solid (a member it butts against): the end is run on into it and cut where it meets it, so it ends on that body's face, flat or round (a tube meeting a tube is coped); a body with mitred ends stops it at its full side, not at the mitre; end nearest is then the end nearer the body. faceAt, a click on a flat face of faceSolid, in place of plane: the end goes to that face's plane, so no plane has to be made first."; useWhen "Use it to cut or extend a weldment member's end to a specific plane, for example to seat a tube on a base plate."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid member required;
    parameter Plane plane optional;
    parameter String end domain ["nearest", "start", "end"] default "nearest";
    parameter Solid body optional;
    parameter Solid faceSolid optional;
    parameter List<Point> faceAt default [];
  }
  steps {
    operation trimExtendMember;
  }
}
