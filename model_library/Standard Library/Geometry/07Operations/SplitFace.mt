MT SplitFace {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Split face: the faces at names are cut in two along the line the plane makes on them (Open CASCADE BRepFeat_SplitShape). The solid is the same, with one more face each: a split line for a draft that changes direction, the edge of a decal, a parting line. tools splits the faces along the lines where other solids' skins meet them, and profiles along sketch outlines projected onto them along the sketch normal (a split line drawn in a sketch); with either, the plane is not used. keepLoops false splits the face only along the outer outline of each sketch profile, leaving its inner loops (holes) out; true (the default) splits along every loop. planeAt, a click on a flat face (of planeSolid, or of the solid itself when planeSolid is empty), stands for the plane: the face's own plane, moved planeOffset along its outward normal, so no plane has to be made first."; useWhen "Use it to cut specific faces in two along a line created by a plane, without splitting the whole solid."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Plane plane optional;
    parameter List<Solid> tools default [];
    parameter List<ClosedProfile> profiles default [];
    parameter Boolean keepLoops default true;
    parameter List<Point> planeAt default [];
    parameter Solid planeSolid optional;
    parameter Length planeOffset domain [-100 m,100 m] default 0 m;
  }
  algorithm {
    operation splitFace;
  }
}
