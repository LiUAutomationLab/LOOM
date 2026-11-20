MT WindshieldPanel {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "One flat windshield pane on a nose: the four corners lie on the nose skin at two stations (sFore, sAft behind the tip) and two angles around the section. Matching chords of two circles are parallel, so the four corners are coplanar and form a trapezoid. direction -1 measures sFore and sAft along +x from the tip."; }
  methodSignature {
    input Length tipX source configuration.tipX;
    input Length sFore source configuration.sFore;
    input Length sAft source configuration.sAft;
    input Angle startAngle source configuration.startAngle;
    input Angle endAngle source configuration.endAngle;
    input Length noseLength source configuration.noseLength;
    input Length radius source configuration.radius;
    input Real bluntness source configuration.bluntness;
    input Length droop source configuration.droop;
    input Length thickness source configuration.thickness;
    input Real direction source configuration.direction;
    output Solid pane source algorithm.pane.solid;
    output List<Point> corners source algorithm.pane.corners;
  }
  configuration {
    parameter Length tipX default 7 m;
    parameter Length sFore default 1.8 m;
    parameter Length sAft default 2.8 m;
    parameter Angle startAngle default 30 deg;
    parameter Angle endAngle default 58 deg;
    parameter Length noseLength domain [0.5 m,30 m] default 4 m;
    parameter Length radius domain [0.2 m,10 m] default 1.5 m;
    parameter Real bluntness domain [0,1] default 0.5;
    parameter Length droop domain [-5 m,5 m] default 0.3 m;
    parameter Length thickness domain [0.002 m,0.2 m] default 0.03 m;
    parameter Real direction domain [-1,1] default 1;
  }
  algorithm {
    check inputs.sFore < inputs.sAft;
    check inputs.startAngle < inputs.endAngle;
    module NoseConfigurator.library.NoseShape fore;
    module NoseConfigurator.library.NoseShape aft;
    fore.s = inputs.sFore; fore.noseLength = inputs.noseLength; fore.radius = inputs.radius;
    fore.bluntness = inputs.bluntness; fore.droop = inputs.droop;
    aft.s = inputs.sAft; aft.noseLength = inputs.noseLength; aft.radius = inputs.radius;
    aft.bluntness = inputs.bluntness; aft.droop = inputs.droop;
    // Corners A, B on the fore section and C, D on the aft one, counter-clockwise seen from outside.
    // Mirrored along x (direction -1), the two angles swap corners so that the pane still faces outward.
    check inputs.direction * inputs.direction == 1;
    let Angle first = if inputs.direction > 0 then inputs.endAngle else inputs.startAngle;
    let Angle second = if inputs.direction > 0 then inputs.startAngle else inputs.endAngle;
    module Geometry.Solids.PlanarQuadPlate pane;
    pane.ax = inputs.tipX - inputs.direction * inputs.sFore; pane.ay = fore.sectionRadius * cos(algorithm.first); pane.az = fore.centerZ + fore.sectionRadius * sin(algorithm.first);
    pane.bx = inputs.tipX - inputs.direction * inputs.sFore; pane.by = fore.sectionRadius * cos(algorithm.second); pane.bz = fore.centerZ + fore.sectionRadius * sin(algorithm.second);
    pane.cx = inputs.tipX - inputs.direction * inputs.sAft; pane.cy = aft.sectionRadius * cos(algorithm.second); pane.cz = aft.centerZ + aft.sectionRadius * sin(algorithm.second);
    pane.dx = inputs.tipX - inputs.direction * inputs.sAft; pane.dy = aft.sectionRadius * cos(algorithm.first); pane.dz = aft.centerZ + aft.sectionRadius * sin(algorithm.first);
    pane.thickness = inputs.thickness;
  }
}
