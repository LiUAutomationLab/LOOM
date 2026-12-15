MT SweepSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A surface made by sweeping an open curve along a path: a gutter, a duct wall, a trim strip. mode corrected keeps the profile from twisting on a curved path, frenet follows the path curvature, fixed keeps every section parallel to the first. pathAt sweeps along edges of a solid straight away: the edges of solid nearest those points, joined end to end (as EdgeChainCurve), so no separate path curve is needed; path is then left unset."; useWhen "Use it to create a surface by sweeping an open profile curve along a curved path, like a gutter or duct wall."; }
  outputs {
    value Curve profile source parameters.profile;
    value Curve path source parameters.path optional;
    value String mode source parameters.mode;
    value Solid solid source parameters.solid optional;
    value List<Point> pathAt source parameters.pathAt;
    output Surface surface;
  }
  parameters {
    parameter Curve profile required;
    parameter Curve path optional;
    parameter String mode domain ["corrected", "frenet", "fixed"] default "corrected";
    parameter Solid solid optional;
    parameter List<Point> pathAt default [];
  }
  steps {
    operation sweepSurface;
  }
}
