MT WingSectionAtStation {
  descriptor { usage Template; }
  naturalLanguage { summary "Evaluate the wing laws at one station. The centre leading edge locates spar and hinge points, and the offset plate plane centres the extrusion on the station."; }
  methodSignature {
    input Length station source configuration.station;
    input Length span source configuration.span;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Length sweep source configuration.sweep;
    input Length tipRise source configuration.tipRise;
    input Angle tipTwist source configuration.tipTwist;
    input Real thickness source configuration.thickness;
    input Real thicknessChange source configuration.thicknessChange;
    input Length ribThickness source configuration.ribThickness;
    input Real side source configuration.side;
    input Angle roll source configuration.roll;
    input Length rootOffset source configuration.rootOffset;
    input Length originX source configuration.originX;
    input Length originY source configuration.originY;
    input Length originZ source configuration.originZ;
    output Length chord source algorithm.chord;
    output Angle twist source algorithm.twist;
    output Real thicknessRatio source algorithm.thicknessRatio;
    output Point leadingEdge source algorithm.center.point;
    output Plane platePlane source algorithm.plane.plane;
  }
  configuration {
    parameter Length station required;
    parameter Length span required;
    parameter Length rootChord required;
    parameter Length tipChord required;
    parameter Length sweep required;
    parameter Length tipRise required;
    parameter Angle tipTwist required;
    parameter Real thickness required;
    parameter Real thicknessChange required;
    parameter Length ribThickness required;
    parameter Real side required;
    parameter Angle roll required;
    parameter Length rootOffset required;
    parameter Length originX required;
    parameter Length originY required;
    parameter Length originZ required;
  }
  algorithm {
    check inputs.span > 0 m;
    check inputs.station >= 0 m;
    check inputs.station <= inputs.span;
    check inputs.side * inputs.side == 1;
    let Real eta = inputs.station / inputs.span;
    let Length chord = inputs.rootChord + eta * (inputs.tipChord - inputs.rootChord);
    let Angle twist = eta * inputs.tipTwist;
    let Real thicknessRatio = inputs.thickness + eta * inputs.thicknessChange;

    let Real sy = inputs.side * cos(inputs.roll);
    let Real sz = sin(inputs.roll);
    let Real ty = -inputs.side * sin(inputs.roll);
    let Real tz = cos(inputs.roll);
    let Length along = inputs.rootOffset + inputs.station;
    let Length rise = eta * inputs.tipRise;
    let Length leX = inputs.originX + eta * inputs.sweep;
    let Length leY = inputs.originY + along * sy + rise * ty;
    let Length leZ = inputs.originZ + along * sz + rise * tz;
    let Length half = inputs.ribThickness / 2;

    module Geometry.Points.PointXYZ center;
    center.x = leX;
    center.y = leY;
    center.z = leZ;
    module Geometry.Points.PointXYZ plateOrigin;
    plateOrigin.x = leX;
    plateOrigin.y = leY - half * sy;
    plateOrigin.z = leZ - half * sz;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    plane.point = plateOrigin.point;
    plane.nx = 0;
    plane.ny = sy;
    plane.nz = sz;
  }
}
