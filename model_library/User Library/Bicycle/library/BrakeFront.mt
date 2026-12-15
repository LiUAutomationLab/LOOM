MT BrakeFront {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; role Part; version "0.1"; usage Template; }
  about { summary "Front hydraulic disc caliper: two halves straddling the rotor, bridge, pads, banjo and the adapter to the fork dropout. Built in the steering frame: it turns with the fork."; }
  outputs {
    output List<Solid> parts source steps.parts;
  }
  parameters {
    parameter Length rake domain [0.02 m,0.07 m] default 0.0455 m;
    parameter Length wheelR domain [0.2 m,0.45 m] default 0.34 m;
    parameter Length headTopX domain [0.6 m,1.1 m] default 0.795 m;
    parameter Length headTopZ domain [0.6 m,1.0 m] default 0.855 m;
    parameter Angle headAngle domain [60 deg,85 deg] default 73 deg;
    parameter Length headLen domain [0.08 m,0.3 m] default 0.17 m;
  }
  steps {
    let List<Solid> parts = [];
    let Length az = inputs.wheelR;
    let Length hbx = inputs.headTopX + inputs.headLen * cos(inputs.headAngle);
    let Length hbz = inputs.headTopZ - inputs.headLen * sin(inputs.headAngle);
    let Length axleToCrown = (hbz - az + inputs.rake * cos(inputs.headAngle)) / sin(inputs.headAngle);
    let Length fx = hbx + axleToCrown * cos(inputs.headAngle) + inputs.rake * sin(inputs.headAngle);
    module Bicycle.library.Strut caliperOuterfront_1;
    caliperOuterfront_1.x1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    caliperOuterfront_1.y1 = -0.062 m;
    caliperOuterfront_1.z1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    caliperOuterfront_1.x2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    caliperOuterfront_1.y2 = -0.0415 m;
    caliperOuterfront_1.z2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    caliperOuterfront_1.radius = 0.016 m;
    caliperOuterfront_1.material = "Aluminium 6061";
    module Geometry.Operations.BodyAppearance caliperOuterfront1Paint;
    caliperOuterfront1Paint.solid = caliperOuterfront_1.solid;
    caliperOuterfront1Paint.colour = "#26272a";
    append caliperOuterfront1Paint.solid to parts;
    module Bicycle.library.Strut caliperInnerfront_2;
    caliperInnerfront_2.x1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    caliperInnerfront_2.y1 = -0.0305 m;
    caliperInnerfront_2.z1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    caliperInnerfront_2.x2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    caliperInnerfront_2.y2 = -0.026 m;
    caliperInnerfront_2.z2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    caliperInnerfront_2.radius = 0.014 m;
    caliperInnerfront_2.material = "Aluminium 6061";
    module Geometry.Operations.BodyAppearance caliperInnerfront2Paint;
    caliperInnerfront2Paint.solid = caliperInnerfront_2.solid;
    caliperInnerfront2Paint.colour = "#26272a";
    append caliperInnerfront2Paint.solid to parts;
    module Bicycle.library.Strut caliperBridgefront_3;
    caliperBridgefront_3.x1 = (((fx + 0.0885 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.0885 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    caliperBridgefront_3.y1 = -0.062 m;
    caliperBridgefront_3.z1 = (((fx + 0.0885 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.0885 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    caliperBridgefront_3.x2 = (((fx + 0.0885 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.0885 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    caliperBridgefront_3.y2 = -0.026 m;
    caliperBridgefront_3.z2 = (((fx + 0.0885 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.0885 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    caliperBridgefront_3.radius = 0.006 m;
    caliperBridgefront_3.material = "Aluminium 6061";
    module Geometry.Operations.BodyAppearance caliperBridgefront3Paint;
    caliperBridgefront3Paint.solid = caliperBridgefront_3.solid;
    caliperBridgefront3Paint.colour = "#26272a";
    append caliperBridgefront3Paint.solid to parts;
    module Bicycle.library.Strut padOuterfront_4;
    padOuterfront_4.x1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    padOuterfront_4.y1 = -0.0415 m;
    padOuterfront_4.z1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    padOuterfront_4.x2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    padOuterfront_4.y2 = -0.037 m;
    padOuterfront_4.z2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    padOuterfront_4.radius = 0.012 m;
    padOuterfront_4.material = "Brass";
    append padOuterfront_4.solid to parts;
    module Bicycle.library.Strut padInnerfront_5;
    padInnerfront_5.x1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    padInnerfront_5.y1 = -0.035 m;
    padInnerfront_5.z1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    padInnerfront_5.x2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    padInnerfront_5.y2 = -0.0305 m;
    padInnerfront_5.z2 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    padInnerfront_5.radius = 0.012 m;
    padInnerfront_5.material = "Brass";
    append padInnerfront_5.solid to parts;
    module Bicycle.library.Ball hoseBanjofront_6;
    hoseBanjofront_6.x = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    hoseBanjofront_6.y = -0.0695 m;
    hoseBanjofront_6.z = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    hoseBanjofront_6.radius = 0.0065 m;
    hoseBanjofront_6.material = "Rubber";
    append hoseBanjofront_6.solid to parts;
    module Bicycle.library.Strut caliperAdapterfront_7;
    caliperAdapterfront_7.x1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * sin(inputs.headAngle) - ((az + 0.072 m * cos(40 deg)) - hbz) * (0 - cos(inputs.headAngle)));
    caliperAdapterfront_7.y1 = -0.062 m;
    caliperAdapterfront_7.z1 = (((fx + 0.072 m * sin(40 deg)) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.072 m * cos(40 deg)) - hbz) * sin(inputs.headAngle));
    caliperAdapterfront_7.x2 = (((fx + 0.004 m) - hbx) * sin(inputs.headAngle) - ((az + 0.009 m) - hbz) * (0 - cos(inputs.headAngle)));
    caliperAdapterfront_7.y2 = -0.053 m;
    caliperAdapterfront_7.z2 = (((fx + 0.004 m) - hbx) * (0 - cos(inputs.headAngle)) + ((az + 0.009 m) - hbz) * sin(inputs.headAngle));
    caliperAdapterfront_7.radius = 0.005 m;
    caliperAdapterfront_7.material = "Aluminium 6061";
    append caliperAdapterfront_7.solid to parts;
  }
}
