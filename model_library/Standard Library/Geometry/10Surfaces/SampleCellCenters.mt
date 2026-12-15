MT SampleCellCenters {
  descriptor { usage Template; }
  about { summary "Evaluate each UV cell centre on a native bilinear surface. Divisions count cells; points, normals and UV retain the same row/column addresses."; useWhen "Use it to get points, normals, and UVs at the center of each cell on a bilinear surface."; }
  outputs {
    output List<List<Point>> points source steps.points;
    output List<List<List<Real>>> normals source steps.normals;
    output List<List<List<Real>>> uv source steps.uv;
  }
  parameters {
    parameter Surface surface required;
    parameter Integer uDivisions domain [1,16] default 4;
    parameter Integer vDivisions domain [1,16] default 4;
  }
  steps {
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
