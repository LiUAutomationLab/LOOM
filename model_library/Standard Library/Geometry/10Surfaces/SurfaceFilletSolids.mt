MT SurfaceFilletSolids {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A rolling-ball fillet of the given radius between a face of solid A and a face of a separate solid B that crosses it (a boss through a plate, a box through a box). atA and atB are points on the two faces, on the outside of the other solid. trim both: the two solids joined into one with the fillet in the corner; first: A with the fillet material added, B left as it is; none: the fillet material alone. fillet is the rolling-ball faces as a surface. Refused when the faces do not meet, or when the ball does not fit between them."; useWhen "Use it to round the intersection where one solid crosses another, like a boss through a plate."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Surface fillet;
  }
  configuration {
    parameter Solid solidA required;
    parameter Point atA required;
    parameter Solid solidB required;
    parameter Point atB required;
    parameter Length radius default 5 mm;
    parameter String trim domain ["both", "first", "none"] default "both";
  }
  algorithm {
    operation surfaceFilletSolids;
  }
}
