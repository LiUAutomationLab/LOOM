MT RebuildSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Rebuilds a surface (of one face) as a clean B-spline: pointsU by pointsV control points at degreeU and degreeV, evenly spaced, fitted as close as they can come to the original (least squares, the corners held). deviation is the largest distance between the two, so the cost of a lighter surface is known. Use it to make an imported or fitted surface light and fair before it is shaped by its points, or to give two surfaces the same structure before they are matched."; useWhen "Use it to clean up a heavy or uneven surface into a few evenly spaced control points of the degree you choose."; }
  outputs {
    output Surface surface;
    output Length deviation;
  }
  parameters {
    parameter Surface surface required;
    parameter Integer pointsU domain [2,60] default 6;
    parameter Integer pointsV domain [2,60] default 6;
    parameter Integer degreeU domain [1,7] default 3;
    parameter Integer degreeV domain [1,7] default 3;
  }
  steps {
    operation rebuildSurface;
  }
}
