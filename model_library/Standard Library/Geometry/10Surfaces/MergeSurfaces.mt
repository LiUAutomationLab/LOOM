MT MergeSurfaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Makes two surfaces that meet along an edge into one B-spline surface: the edge they share goes, and the new surface runs smoothly across where it was. points is how many control points it has across both (along the shared edge it has 8), degree the degree both ways. The edges must meet within tolerance. deviation is the largest distance from the two originals. Use it to join patches into one before shaping it by its points, or to take a kink out along a seam."; useWhen "Use it to join two side-by-side surfaces into one smooth surface with no seam."; }
  outputs {
    output Surface surface;
    output Length deviation;
  }
  parameters {
    parameter Surface first required;
    parameter Surface second required;
    parameter Integer degree domain [1,7] default 3;
    parameter Integer points domain [0,60] default 12;
    parameter Length tolerance domain [0.000001 m,0.01 m] default 0.1 mm;
  }
  steps {
    operation mergeSurfaces;
  }
}
