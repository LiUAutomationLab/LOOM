MT SampleGrid {
  descriptor { usage Template; }
  naturalLanguage { summary "Sample native points and corresponding unit normals on a normalized UV grid. Rows and columns count samples, including both boundaries."; }
  methodSignature {
    input Surface surface source configuration.surface;
    input Integer rows source configuration.rows;
    input Integer columns source configuration.columns;
    output List<List<Point>> points source algorithm.points;
    output List<List<List<Real>>> normals source algorithm.normals;
    output List<List<List<Real>>> uv source algorithm.uv;
  }
  configuration {
    parameter Surface surface required;
    parameter Integer rows domain [2,32] default 7;
    parameter Integer columns domain [2,32] default 9;
  }
  algorithm {
    let List<List<Point>> points = [];
    let List<List<List<Real>>> normals = [];
    let List<List<List<Real>>> uv = [];
    for each row in range(inputs.rows) {
      let List<Point> rowPoints = [];
      let List<List<Real>> rowNormals = [];
      let List<List<Real>> rowUV = [];
      for each column in range(inputs.columns) {
        let Real u = row / (inputs.rows - 1);
        let Real v = column / (inputs.columns - 1);
        module Geometry.Surfaces.SurfacePointNormal sample;
        sample.surface = inputs.surface;
        sample.u = u;
        sample.v = v;
        append sample.point to rowPoints;
        append sample.normal to rowNormals;
        append [u,v] to rowUV;
      }
      append rowPoints to points;
      append rowNormals to normals;
      append rowUV to uv;
    }
  }
}
