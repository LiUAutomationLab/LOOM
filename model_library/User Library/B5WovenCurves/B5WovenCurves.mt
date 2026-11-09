MT B5WovenCurves {
  descriptor { usage Template; }
  naturalLanguage { summary "Two families of native interpolated threads, offset along a sampled native patch normal. Change rise or twist to inspect tilted and curved variants."; }
  methodSignature {
    input Integer rows source configuration.rows;
    input Integer columns source configuration.columns;
    input Length width source configuration.width;
    input Length depth source configuration.depth;
    input Length offset source configuration.offset;
    input Length riseX source configuration.riseX;
    input Length riseY source configuration.riseY;
    input Length twist source configuration.twist;
    input Integer phase source configuration.phase;
    output List<Curve> rowCurves source algorithm.rows.curves;
    output List<Curve> columnCurves source algorithm.columns.curves;
    output Surface support source algorithm.patch.surface;
    output List<List<Point>> samplePoints source algorithm.samples.points;
    output List<List<List<Real>>> sampleNormals source algorithm.samples.normals;
    output List<List<List<Real>>> sampleUV source algorithm.samples.uv;
  }
  configuration {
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

  algorithm {
    module Geometry.Surfaces.RectangularPatch patch;
    module Geometry.Surfaces.SampleGrid samples;
    module Geometry.Points.WeaveGrid weave;
    module Geometry.Curves.InterpolateRows rows;
    module Geometry.Curves.InterpolateRows columns;

    patch.width = inputs.width; patch.depth = inputs.depth;
    patch.riseX = inputs.riseX; patch.riseY = inputs.riseY; patch.twist = inputs.twist;
    samples.surface = algorithm.patch.surface;
    samples.rows = inputs.rows; samples.columns = inputs.columns;
    weave.points = algorithm.samples.points; weave.normals = algorithm.samples.normals;
    weave.offset = inputs.offset; weave.phase = inputs.phase;
    rows.rows = algorithm.weave.rowPoints;
    columns.rows = algorithm.weave.columnPoints;
  }
}
