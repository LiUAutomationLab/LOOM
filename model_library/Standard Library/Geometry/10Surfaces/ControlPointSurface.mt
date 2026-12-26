MT ControlPointSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A surface drawn by its control points, as class-A surfacing is done (car bodies, phones, appliances): a grid of points, row by row, each row columns points long, and the degree each way (degreeU down the rows, degreeV along a row; 3 is the usual, 1 is flat between the points). The surface does not pass through the points; it is pulled toward them, so moving one point bends the surface smoothly around it and a straight row keeps it fair. A degree above the points less one is lowered to it. In the 3D view, Edit points shows the grid: drag a point, a whole row or column, or along the surface's normal."; useWhen "Use it for a smooth, fair surface you shape by moving a few control points, the way Alias and ICEM patches are made."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter List<Point> points required;
    parameter Integer columns domain [2,60] default 4;
    parameter Integer degreeU domain [1,7] default 3;
    parameter Integer degreeV domain [1,7] default 3;
  }
  steps {
    operation controlPointSurface;
  }
}
