MT SurfacePointNormal {
  descriptor { usage Template; }
  about { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; useWhen "Use it to get the 3D point and normal vector at specific u, v parameters on a surface."; }
  outputs {
    output Point point;
    output List<Real> normal;
  }
  parameters {
    parameter Surface surface required;
    parameter Real u domain [0,1] default 0;
    parameter Real v domain [0,1] default 0;
  }
  steps {
    operation surfacePointNormal;
  }
}
