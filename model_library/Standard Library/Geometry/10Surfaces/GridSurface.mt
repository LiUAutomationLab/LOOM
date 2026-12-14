MT GridSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A surface through every point of a grid: the points row by row, each row columns points long (a cubic B-spline interpolation, so the surface passes through all of them). Use it for a skin measured or read at a grid of points, one module instead of a spline per row and a loft; thicken it, trim it or cut a part from it."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter List<Point> points required;
    parameter Integer columns domain [2,200] default 4;
  }
  algorithm {
    operation gridSurface;
  }
}
