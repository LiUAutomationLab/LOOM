MT PanelPose {
  descriptor { usage Template; }
  naturalLanguage { summary "Finite-thickness accordion kinematics in MT. Alternating hinge offsets produce separated stacks at 90 degrees; no collision solver is implied."; }
  methodSignature {
    input Length openingWidth source configuration.openingWidth;
    input Length pitch source configuration.pitch;
    input Length thickness source configuration.thickness;
    input Length gap source configuration.gap;
    input Length mount source configuration.mount;
    input Integer index source configuration.index;
    input Boolean right source configuration.right;
    input Angle angle source configuration.angle;
    input Integer direction source configuration.direction;
    output Point origin source algorithm.origin;
    output Angle heading source algorithm.heading;
    output Point hinge source algorithm.hinge;
  }
  configuration {
    parameter Length openingWidth default 4 m;
    parameter Length pitch default 1 m;
    parameter Length thickness default 40 mm;
    parameter Length gap default 8 mm;
    parameter Length mount default 93 mm;
    parameter Integer index default 0;
    parameter Boolean right default false;
    parameter Angle angle default 0 deg;
    parameter Integer direction default 1;
  }
  algorithm {
    check inputs.angle >= 0 deg and inputs.angle <= 90 deg;
    check inputs.direction == 1 or inputs.direction == -1;
    let Real parity = if inputs.index%2 == 0 then 1 / 1 else -1 / 1;
    let Length h = (inputs.thickness+inputs.gap)/2;
    let Length advance = inputs.pitch*cos(inputs.angle)+2*h*sin(inputs.angle);
    let Length jx = if inputs.right then inputs.openingWidth-inputs.index*advance else inputs.index*advance;
    let Length jy = inputs.direction*(inputs.mount+h+(if inputs.index%2 == 0 then 0 m else inputs.pitch*sin(inputs.angle)-2*h*cos(inputs.angle)));
    let Angle heading = (if inputs.right then -1 else 1)*inputs.direction*parity*inputs.angle;
    let Length ox = if inputs.right then jx-inputs.pitch*cos(inputs.angle)-h*sin(inputs.angle)+inputs.gap/2*cos(inputs.angle) else jx+h*sin(inputs.angle)+inputs.gap/2*cos(inputs.angle);
    let Length oy = if inputs.right then jy+inputs.direction*parity*(inputs.pitch*sin(inputs.angle)-h*cos(inputs.angle)-inputs.gap/2*sin(inputs.angle)) else jy+inputs.direction*parity*(-h*cos(inputs.angle)+inputs.gap/2*sin(inputs.angle));
    let Point origin = {coordinates:[ox,oy,0 m]};
    let Point hinge = {coordinates:[jx,jy,0 m]};
  }
}
