// expected volume: 24364.3 mm3
MT MirrorBackPatches {
  descriptor { usage Template; }
  about { summary "Skill example (curved-product, reference=patches): the back of a door mirror housing laid out as four control-point patches. Every inner edge is tangent by construction: the patches share the row of points on it, and the rows on either side lie in line with it. The patches are built 10 mm larger than the housing all round, merged into one surface (no seam is wanted on the back), trimmed by the outline, then thickened. Move a point near the middle and all four follow; the joins stay smooth."; }
  outputs { output Solid solid source steps.wall.solid; }
  parameters {
    parameter Length wall domain [0.001 m,0.005 m] default 2.5 mm;
  }
  steps {
    // Four four-sided patches, 140 x 100 mm in all: 10 mm past the housing on every side, so the trim, not the patch edge, makes the outline.
    // Inner edges tangent: the shared row is the same points, and the rows either side of it are in one straight line with it.
    module Geometry.Surfaces.ControlPointSurface nearLeft; nearLeft.columns = 4; nearLeft.points = [Pick(-70 mm, -50 mm, -1.49 mm), Pick(-46.67 mm, -50 mm, 6.96 mm), Pick(-23.33 mm, -50 mm, 12.03 mm), Pick(0 mm, -50 mm, 12.03 mm), Pick(-70 mm, -33.33 mm, 6.45 mm), Pick(-46.67 mm, -33.33 mm, 14.89 mm), Pick(-23.33 mm, -33.33 mm, 19.96 mm), Pick(0 mm, -33.33 mm, 19.96 mm), Pick(-70 mm, -16.67 mm, 11.21 mm), Pick(-46.67 mm, -16.67 mm, 19.66 mm), Pick(-23.33 mm, -16.67 mm, 24.72 mm), Pick(0 mm, -16.67 mm, 24.72 mm), Pick(-70 mm, 0 mm, 11.21 mm), Pick(-46.67 mm, 0 mm, 19.66 mm), Pick(-23.33 mm, 0 mm, 24.72 mm), Pick(0 mm, 0 mm, 24.72 mm)];
    module Geometry.Surfaces.ControlPointSurface nearRight; nearRight.columns = 4; nearRight.points = [Pick(0 mm, -50 mm, 12.03 mm), Pick(23.33 mm, -50 mm, 12.03 mm), Pick(46.67 mm, -50 mm, 6.96 mm), Pick(70 mm, -50 mm, -1.49 mm), Pick(0 mm, -33.33 mm, 19.96 mm), Pick(23.33 mm, -33.33 mm, 19.96 mm), Pick(46.67 mm, -33.33 mm, 14.89 mm), Pick(70 mm, -33.33 mm, 6.45 mm), Pick(0 mm, -16.67 mm, 24.72 mm), Pick(23.33 mm, -16.67 mm, 24.72 mm), Pick(46.67 mm, -16.67 mm, 19.66 mm), Pick(70 mm, -16.67 mm, 11.21 mm), Pick(0 mm, 0 mm, 24.72 mm), Pick(23.33 mm, 0 mm, 24.72 mm), Pick(46.67 mm, 0 mm, 19.66 mm), Pick(70 mm, 0 mm, 11.21 mm)];
    module Geometry.Surfaces.ControlPointSurface farLeft; farLeft.columns = 4; farLeft.points = [Pick(-70 mm, 0 mm, 11.21 mm), Pick(-46.67 mm, 0 mm, 19.66 mm), Pick(-23.33 mm, 0 mm, 24.72 mm), Pick(0 mm, 0 mm, 24.72 mm), Pick(-70 mm, 16.67 mm, 11.21 mm), Pick(-46.67 mm, 16.67 mm, 19.66 mm), Pick(-23.33 mm, 16.67 mm, 24.72 mm), Pick(0 mm, 16.67 mm, 24.72 mm), Pick(-70 mm, 33.33 mm, 6.45 mm), Pick(-46.67 mm, 33.33 mm, 14.89 mm), Pick(-23.33 mm, 33.33 mm, 19.96 mm), Pick(0 mm, 33.33 mm, 19.96 mm), Pick(-70 mm, 50 mm, -1.49 mm), Pick(-46.67 mm, 50 mm, 6.96 mm), Pick(-23.33 mm, 50 mm, 12.03 mm), Pick(0 mm, 50 mm, 12.03 mm)];
    module Geometry.Surfaces.ControlPointSurface farRight; farRight.columns = 4; farRight.points = [Pick(0 mm, 0 mm, 24.72 mm), Pick(23.33 mm, 0 mm, 24.72 mm), Pick(46.67 mm, 0 mm, 19.66 mm), Pick(70 mm, 0 mm, 11.21 mm), Pick(0 mm, 16.67 mm, 24.72 mm), Pick(23.33 mm, 16.67 mm, 24.72 mm), Pick(46.67 mm, 16.67 mm, 19.66 mm), Pick(70 mm, 16.67 mm, 11.21 mm), Pick(0 mm, 33.33 mm, 19.96 mm), Pick(23.33 mm, 33.33 mm, 19.96 mm), Pick(46.67 mm, 33.33 mm, 14.89 mm), Pick(70 mm, 33.33 mm, 6.45 mm), Pick(0 mm, 50 mm, 12.03 mm), Pick(23.33 mm, 50 mm, 12.03 mm), Pick(46.67 mm, 50 mm, 6.96 mm), Pick(70 mm, 50 mm, -1.49 mm)];

    // No seam is wanted on the back, so the four become one surface: left and right first, then near and far. deviation says how far it moved
    module Geometry.Surfaces.MergeSurfaces near; near.first = nearLeft.surface; near.second = nearRight.surface; near.points = 8;
    module Geometry.Surfaces.MergeSurfaces far; far.first = farLeft.surface; far.second = farRight.surface; far.points = 8;
    module Geometry.Surfaces.MergeSurfaces skin; skin.first = near.surface; skin.second = far.surface; skin.points = 8;

    // Build too large, then trim: the outline (starting mid-side, so all four corners round) is drawn flat, pushed through the skin, and the middle is kept
    module Geometry.Curves.RoundedPolyline outline; outline.points = [Pick(0 mm, -40 mm, 0 mm), Pick(60 mm, -40 mm, 0 mm), Pick(60 mm, 40 mm, 0 mm), Pick(-60 mm, 40 mm, 0 mm), Pick(-60 mm, -40 mm, 0 mm), Pick(0 mm, -40 mm, 0 mm)]; outline.radius = 22 mm;
    module Geometry.Planes.StandardPlane base; base.orientation = "XY";
    module Geometry.Surfaces.TrimSurface housing; housing.surface = skin.surface; housing.curves = [outline.curve]; housing.plane = base.plane; housing.keep = Pick(0 mm, 0 mm, 28 mm);

    // The wall goes inward, under the skin the light runs over
    module Geometry.Surfaces.ThickenSurface wall; wall.surface = housing.surface; wall.thickness = inputs.wall; wall.side = "reverse";
  }
}
