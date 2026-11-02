MT NacaCamberPoint {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "Point on the mean camber line of a NACA four-digit section at a chord fraction, placed, twisted, rolled and mirrored like NacaFourDigitProfile, with the local half thickness. The square root in the thickness law is computed with six Newton steps."; }
  methodSignature {
    value Length chord source configuration.chord;
    value Real maxCamber source configuration.maxCamber;
    value Real camberPosition source configuration.camberPosition;
    value Real thickness source configuration.thickness;
    value Real fraction source configuration.fraction;
    value Length leadingEdgeX source configuration.leadingEdgeX;
    value Length leadingEdgeY source configuration.leadingEdgeY;
    value Length leadingEdgeZ source configuration.leadingEdgeZ;
    value Angle twist source configuration.twist;
    value Angle roll source configuration.roll;
    value Real side source configuration.side;
    output Point point source algorithm.camber.point;
    output Length halfThickness source algorithm.halfThickness;
  }
  configuration {
    parameter Length chord domain [0.001 m,100 m] default 1 m;
    parameter Real maxCamber domain [0,0.095] default 0.02;
    parameter Real camberPosition domain [0.1,0.9] default 0.4;
    parameter Real thickness domain [0.01,0.4] default 0.12;
    parameter Real fraction domain [0.01,0.99] default 0.25;
    parameter Length leadingEdgeX default 0 m;
    parameter Length leadingEdgeY default 0 m;
    parameter Length leadingEdgeZ default 0 m;
    parameter Angle twist domain [-30 deg,30 deg] default 0 deg;
    parameter Angle roll domain [-180 deg,180 deg] default 0 deg;
    parameter Real side domain [-1,1] default 1;
  }
  algorithm {
    check inputs.side * inputs.side == 1;
    let Real x = inputs.fraction;
    // Square root of x by Newton's method: r <- (r + x / r) / 2, starting from 1.
    let Real r1 = (1 + x) / 2;
    let Real r2 = (r1 + x / r1) / 2;
    let Real r3 = (r2 + x / r2) / 2;
    let Real r4 = (r3 + x / r3) / 2;
    let Real r5 = (r4 + x / r4) / 2;
    let Real s = (r5 + x / r5) / 2;
    let Real halfRatio = 5 * inputs.thickness * (0.2969 * s - 0.1260 * x - 0.3516 * x * x + 0.2843 * x * x * x - 0.1036 * x * x * x * x);
    let Length halfThickness = inputs.chord * halfRatio;
    let Real z = if x < inputs.camberPosition then inputs.maxCamber / (inputs.camberPosition * inputs.camberPosition) * (2 * inputs.camberPosition * x - x * x) else inputs.maxCamber / ((1 - inputs.camberPosition) * (1 - inputs.camberPosition)) * (1 - 2 * inputs.camberPosition + 2 * inputs.camberPosition * x - x * x);
    module Geometry.Points.PointXYZ camber;
    camber.x = inputs.leadingEdgeX + inputs.chord * (x * cos(inputs.twist) + z * sin(inputs.twist));
    // Offset normal to the chord, along the section's thickness direction (0, -side sin(roll), cos(roll)).
    let Length normal = inputs.chord * (z * cos(inputs.twist) - x * sin(inputs.twist));
    camber.y = inputs.leadingEdgeY - inputs.side * normal * sin(inputs.roll);
    camber.z = inputs.leadingEdgeZ + normal * cos(inputs.roll);
  }
}
