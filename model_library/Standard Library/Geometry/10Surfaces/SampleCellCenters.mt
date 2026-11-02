MT SampleCellCenters {
  descriptor { usage Template; }
  naturalLanguage { summary "Evaluate each UV cell centre on a native bilinear surface. Divisions count cells; points, normals and UV retain the same row/column addresses."; }
  methodSignature {
    value Surface surface source configuration.surface;
    value Integer uDivisions source configuration.uDivisions;
    value Integer vDivisions source configuration.vDivisions;
    output List<List<Point>> points source algorithm.points;
    output List<List<List<Real>>> normals source algorithm.normals;
    output List<List<List<Real>>> uv source algorithm.uv;
  }
  configuration {
    parameter Surface surface required;
    parameter Integer uDivisions domain [1,16] default 4;
    parameter Integer vDivisions domain [1,16] default 4;
  }
  algorithm {
    let List<List<Point>> points = [];
    let List<List<List<Real>>> normals = [];
    let List<List<List<Real>>> uv = [];
    for each row in range(inputs.uDivisions) {
      let List<Point> rowPoints = [];
      let List<List<Real>> rowNormals = [];
      let List<List<Real>> rowUV = [];
      for each column in range(inputs.vDivisions) {
        module Geometry.Surfaces.SurfacePointNormal sample;
        sample.surface = inputs.surface;
        sample.u = (row + 0.5) / inputs.uDivisions;
        sample.v = (column + 0.5) / inputs.vDivisions;
        append sample.point to rowPoints;
        append sample.normal to rowNormals;
        append [(row + 0.5) / inputs.uDivisions, (column + 0.5) / inputs.vDivisions] to rowUV;
      }
      append rowPoints to points;
      append rowNormals to normals;
      append rowUV to uv;
    }
  }
}
