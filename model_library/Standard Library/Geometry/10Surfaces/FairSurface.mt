MT FairSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Smooths a surface: it is rebuilt as a thin plate that keeps its boundary and passes through only a few of its own points, so ripples and bumps between them go. smoothness 1 keeps only the boundary; smaller values hold more of the original shape. at fairs only the faces nearest those points of a surface of several faces (the rest stay as they are). iterations (solver passes, 0: the default 2) and tolerance (how close the plate keeps to the boundary, 0: the default 0.1 mm) tune the fit."; useWhen "Use it to remove ripples and bumps from an existing surface while keeping its boundary and passing through selected points."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface surface required;
    parameter Real smoothness domain [0.01,1] default 0.5;
    parameter List<Point> at default [];
    parameter Integer iterations domain [0,20] default 0;
    parameter Length tolerance domain [0 m,0.01 m] default 0 m;
  }
  algorithm {
    operation fairSurface;
  }
}
