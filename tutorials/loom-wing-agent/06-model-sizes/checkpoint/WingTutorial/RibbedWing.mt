MT RibbedWing {
  descriptor { usage Template; }
  naturalLanguage { summary "A left half wing with ribs. The wing solid is hidden so that the ribs inside it are visible. Two ribs are written by hand; tutorial 5 lets the assistant add the rest."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    input Length ribThickness source configuration.ribThickness;
    output Solid wing source algorithm.wingVolume.solid;
    output List<Solid> ribs source algorithm.ribs;
    output Solid spar source algorithm.spar.solid;
  }
  configuration {
    parameter Length span domain [1 m, 60 m] default 10 m;
    parameter Angle sweep domain [-30 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.2 m, 20 m] default 3 m;
    parameter Length tipChord domain [0.2 m, 20 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
    parameter Length ribThickness domain [0.002 m, 0.2 m] default 0.02 m;
  }
  algorithm {
    let Length rootQuarterX = 0.25 * inputs.rootChord;
    let Length sparThickness = 0.02 m;
    let Length halfSpan = inputs.span / 2;
    let Length tipQuarterX = halfSpan * sin(inputs.sweep) / cos(inputs.sweep) + 0.25 * inputs.tipChord;

    module WingTutorial.WingSkin skin;
    skin.span = inputs.span;
    skin.sweep = inputs.sweep;
    skin.rootChord = inputs.rootChord;
    skin.tipChord = inputs.tipChord;
    skin.upperStrength = inputs.upperStrength;
    skin.lowerStrength = inputs.lowerStrength;
    module Geometry.Solids.ClosedSurfaceSolid wingVolume;
    wingVolume.surfaces = [skin.upperSkin, skin.lowerSkin, skin.rootCap, skin.tipCap];

    // Ribs at fixed fractions of the half span, so they follow any configured span.
    module WingTutorial.WingRib rib0;
    rib0.span = inputs.span;
    rib0.sweep = inputs.sweep;
    rib0.rootChord = inputs.rootChord;
    rib0.tipChord = inputs.tipChord;
    rib0.upperStrength = inputs.upperStrength;
    rib0.lowerStrength = inputs.lowerStrength;
    rib0.station = -0.2 * halfSpan;
    rib0.thickness = inputs.ribThickness;

    module WingTutorial.WingRib rib1;
    rib1.span = inputs.span;
    rib1.sweep = inputs.sweep;
    rib1.rootChord = inputs.rootChord;
    rib1.tipChord = inputs.tipChord;
    rib1.upperStrength = inputs.upperStrength;
    rib1.lowerStrength = inputs.lowerStrength;
    rib1.station = -0.4 * halfSpan;
    rib1.thickness = inputs.ribThickness;

    module WingTutorial.WingRib rib2;
    rib2.span = inputs.span;
    rib2.sweep = inputs.sweep;
    rib2.rootChord = inputs.rootChord;
    rib2.tipChord = inputs.tipChord;
    rib2.upperStrength = inputs.upperStrength;
    rib2.lowerStrength = inputs.lowerStrength;
    rib2.station = -0.6 * halfSpan;
    rib2.thickness = inputs.ribThickness;

    module WingTutorial.WingRib rib3;
    rib3.span = inputs.span;
    rib3.sweep = inputs.sweep;
    rib3.rootChord = inputs.rootChord;
    rib3.tipChord = inputs.tipChord;
    rib3.upperStrength = inputs.upperStrength;
    rib3.lowerStrength = inputs.lowerStrength;
    rib3.station = -0.8 * halfSpan;
    rib3.thickness = inputs.ribThickness;

    let List<Solid> ribs = [rib0.solid, rib1.solid, rib2.solid, rib3.solid];
    outputs.wing.visibility = false;

    module Geometry.Solids.PlanarQuadPlate sparGuide;
    sparGuide.ax = rootQuarterX;
    sparGuide.ay = 0 m;
    sparGuide.az = 0 m - inputs.rootChord;
    sparGuide.bx = tipQuarterX;
    sparGuide.by = 0 m - halfSpan;
    sparGuide.bz = 0 m - inputs.rootChord;
    sparGuide.cx = tipQuarterX;
    sparGuide.cy = 0 m - halfSpan;
    sparGuide.cz = inputs.rootChord;
    sparGuide.dx = rootQuarterX;
    sparGuide.dy = 0 m;
    sparGuide.dz = inputs.rootChord;
    sparGuide.thickness = sparThickness;

    module Geometry.Points.PointXYZ sparFrontPoint;
    sparFrontPoint.x = rootQuarterX - sparGuide.nx * sparThickness / 2;
    sparFrontPoint.y = 0 m - sparGuide.ny * sparThickness / 2;
    sparFrontPoint.z = 0 m;

    module Geometry.Points.PointXYZ sparRearPoint;
    sparRearPoint.x = rootQuarterX + sparGuide.nx * sparThickness / 2;
    sparRearPoint.y = sparGuide.ny * sparThickness / 2;
    sparRearPoint.z = 0 m;

    module Geometry.Planes.PlaneThroughPointNormal sparFrontPlane;
    sparFrontPlane.point = sparFrontPoint.point;
    sparFrontPlane.nx = sparGuide.nx;
    sparFrontPlane.ny = sparGuide.ny;
    sparFrontPlane.nz = sparGuide.nz;

    module Geometry.Planes.PlaneThroughPointNormal sparRearPlane;
    sparRearPlane.point = sparRearPoint.point;
    sparRearPlane.nx = 0.0 - sparGuide.nx;
    sparRearPlane.ny = 0.0 - sparGuide.ny;
    sparRearPlane.nz = 0.0 - sparGuide.nz;

    module Geometry.Solids.SolidBetweenPlanes spar;
    spar.solid = wingVolume.solid;
    spar.firstPlane = sparFrontPlane.plane;
    spar.secondPlane = sparRearPlane.plane;
  }
}
