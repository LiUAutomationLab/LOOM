MT PlaceOnPath {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native placement of one copy of a solid along a path: copy number index of count. The solid is taken to sit at the start of the path. With spacing 0 the copies are spread evenly over the whole path (the first at the start, the last at the end); with a spacing they are that far apart, measured along the path. Orientation identical only slides the copy; follow also turns it to follow the path's direction. Use PatternOnPath for all the copies at once. flip takes the path from its other end: the copies run the other way, and the solid is taken to sit at that end."; useWhen "Use it to position one specific copy of a solid at a calculated index along a path."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Curve path required;
    parameter Integer index domain [0,511] default 0;
    parameter Integer count domain [1,512] default 2;
    parameter Length spacing domain [0 m,10000 m] default 0 m;
    parameter String orientation domain ["follow", "identical"] default "follow";
    parameter Boolean flip default false;
  }
  algorithm {
    operation placeOnPath;
  }
}
