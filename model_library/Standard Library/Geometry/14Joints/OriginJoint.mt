MT OriginJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joint at origins: puts the part's joint origin named origin onto the parent's joint origin named parentOrigin (both made with Joint origin), the points and the axes coinciding; flip turns the part's axis against the parent's (two faces put against each other). kind rigid, revolute, slider or cylindrical gives the motion left, with angle and offset and their stops as the typed joints. kind ball (tilt toward heading within coneAngle, spin within spinMin..spinMax), planar (offsetX, offsetY in the parent origin plane and angle, each within its limits) and pinSlot (angle about the pin, offset along the slot slotX, slotY, slotZ) work at named origins too. relation parallel, perpendicular, pointOnPlane or pointOnLine as on the typed joints. When both origins have an X direction, the joint also lines the X directions up (angle then turns from there)."; useWhen "Use it to align two parts by their named joint origins, for arbitrary point-and-axis frames use RigidJoint."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String origin default "origin";
    parameter Solid parent required;
    parameter String parentOrigin default "origin";
    parameter String kind domain ["rigid", "revolute", "slider", "cylindrical", "ball", "planar", "pinSlot"] default "rigid";
    parameter Boolean flip default false;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Angle angleMin domain [-360 deg,360 deg] default -360 deg;
    parameter Angle angleMax domain [-360 deg,360 deg] default 360 deg;
    parameter Length offset default 0 m;
    parameter Length offsetMin default -1000 m;
    parameter Length offsetMax default 1000 m;
    parameter String relation domain ["coincident", "parallel", "perpendicular", "pointOnPlane", "pointOnLine", "lineOnPlane"] default "coincident";
    parameter Angle tilt domain [0 deg,180 deg] default 0 deg;
    parameter Angle heading domain [-360 deg,360 deg] default 0 deg;
    parameter Angle spin domain [-360 deg,360 deg] default 0 deg;
    parameter Angle coneAngle domain [0 deg,180 deg] default 45 deg;
    parameter Angle spinMin domain [-360 deg,360 deg] default -360 deg;
    parameter Angle spinMax domain [-360 deg,360 deg] default 360 deg;
    parameter Length offsetX default 0 m;
    parameter Length offsetY default 0 m;
    parameter Length offsetXMin default -1000 m;
    parameter Length offsetXMax default 1000 m;
    parameter Length offsetYMin default -1000 m;
    parameter Length offsetYMax default 1000 m;
    parameter Real slotX default 1; parameter Real slotY default 0; parameter Real slotZ default 0;
  }
  algorithm {
    operation originJoint;
  }
}
