MT B5WovenCurves {
  descriptor { usage Template; }
  about { summary "Two families of native interpolated threads, offset along a sampled native patch normal. Change rise or twist to inspect tilted and curved variants."; }
  outputs {
    output List<Curve> rowCurves source steps.rows.curves;
    output List<Curve> columnCurves source steps.columns.curves;
    output Surface support source steps.patch.surface;
    output List<List<Point>> samplePoints source steps.samples.points;
    output List<List<List<Real>>> sampleNormals source steps.samples.normals;
    output List<List<List<Real>>> sampleUV source steps.samples.uv;
  }
  parameters {
    parameter Integer rows domain [2,32] default 7;
    parameter Integer columns domain [2,32] default 9;
    parameter Length width domain [0.01 m,100 m] default 6 m;
    parameter Length depth domain [0.01 m,100 m] default 8 m;
    parameter Length offset domain [0 m,10 m] default 0.1 m;
    parameter Length riseX default 0 m;
    parameter Length riseY default 0 m;
    parameter Length twist default 0 m;
    parameter Integer phase default 0;
  }

  steps {
    module Geometry.Surfaces.RectangularPatch patch;
    module Geometry.Surfaces.SampleGrid samples;
    module Geometry.Points.WeaveGrid weave;
    module Geometry.Curves.InterpolateRows rows;
    module Geometry.Curves.InterpolateRows columns;

    patch.width = inputs.width; patch.depth = inputs.depth;
    patch.riseX = inputs.riseX; patch.riseY = inputs.riseY; patch.twist = inputs.twist;
    samples.surface = steps.patch.surface;
    samples.rows = inputs.rows; samples.columns = inputs.columns;
    weave.points = steps.samples.points; weave.normals = steps.samples.normals;
    weave.offset = inputs.offset; weave.phase = inputs.phase;
    rows.rows = steps.weave.rowPoints;
    columns.rows = steps.weave.columnPoints;
  }
}
