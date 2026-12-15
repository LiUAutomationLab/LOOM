MT BrakeRear {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; role Part; version "0.1"; usage Template; }
  about { summary "Rear hydraulic disc caliper with pads, banjo and the adapter to the rear dropout. Built at the rear axle."; }
  outputs {
    output List<Solid> parts source steps.parts;
  }
  parameters {
    parameter Length wheelR domain [0.2 m,0.45 m] default 0.34 m;
  }
  steps {
    let List<Solid> parts = [];
    let Length az = inputs.wheelR;
    module Bicycle.library.Strut caliperOuterrear_1;
    caliperOuterrear_1.x1 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    caliperOuterrear_1.y1 = -0.062 m;
    caliperOuterrear_1.z1 = ((az + 0.072 m * cos(-35 deg)) - az);
    caliperOuterrear_1.x2 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    caliperOuterrear_1.y2 = -0.0415 m;
    caliperOuterrear_1.z2 = ((az + 0.072 m * cos(-35 deg)) - az);
    caliperOuterrear_1.radius = 0.016 m;
    caliperOuterrear_1.material = "Aluminium 6061";
    module Geometry.Operations.BodyAppearance caliperOuterrear1Paint;
    caliperOuterrear1Paint.solid = caliperOuterrear_1.solid;
    caliperOuterrear1Paint.colour = "#26272a";
    append caliperOuterrear1Paint.solid to parts;
    module Bicycle.library.Strut caliperInnerrear_2;
    caliperInnerrear_2.x1 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    caliperInnerrear_2.y1 = -0.0305 m;
    caliperInnerrear_2.z1 = ((az + 0.072 m * cos(-35 deg)) - az);
    caliperInnerrear_2.x2 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    caliperInnerrear_2.y2 = -0.026 m;
    caliperInnerrear_2.z2 = ((az + 0.072 m * cos(-35 deg)) - az);
    caliperInnerrear_2.radius = 0.014 m;
    caliperInnerrear_2.material = "Aluminium 6061";
    module Geometry.Operations.BodyAppearance caliperInnerrear2Paint;
    caliperInnerrear2Paint.solid = caliperInnerrear_2.solid;
    caliperInnerrear2Paint.colour = "#26272a";
    append caliperInnerrear2Paint.solid to parts;
    module Bicycle.library.Strut caliperBridgerear_3;
    caliperBridgerear_3.x1 = ((0 m + 0.0885 m * sin(-35 deg)) - 0 m);
    caliperBridgerear_3.y1 = -0.062 m;
    caliperBridgerear_3.z1 = ((az + 0.0885 m * cos(-35 deg)) - az);
    caliperBridgerear_3.x2 = ((0 m + 0.0885 m * sin(-35 deg)) - 0 m);
    caliperBridgerear_3.y2 = -0.026 m;
    caliperBridgerear_3.z2 = ((az + 0.0885 m * cos(-35 deg)) - az);
    caliperBridgerear_3.radius = 0.006 m;
    caliperBridgerear_3.material = "Aluminium 6061";
    module Geometry.Operations.BodyAppearance caliperBridgerear3Paint;
    caliperBridgerear3Paint.solid = caliperBridgerear_3.solid;
    caliperBridgerear3Paint.colour = "#26272a";
    append caliperBridgerear3Paint.solid to parts;
    module Bicycle.library.Strut padOuterrear_4;
    padOuterrear_4.x1 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    padOuterrear_4.y1 = -0.0415 m;
    padOuterrear_4.z1 = ((az + 0.072 m * cos(-35 deg)) - az);
    padOuterrear_4.x2 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    padOuterrear_4.y2 = -0.037 m;
    padOuterrear_4.z2 = ((az + 0.072 m * cos(-35 deg)) - az);
    padOuterrear_4.radius = 0.012 m;
    padOuterrear_4.material = "Brass";
    append padOuterrear_4.solid to parts;
    module Bicycle.library.Strut padInnerrear_5;
    padInnerrear_5.x1 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    padInnerrear_5.y1 = -0.035 m;
    padInnerrear_5.z1 = ((az + 0.072 m * cos(-35 deg)) - az);
    padInnerrear_5.x2 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    padInnerrear_5.y2 = -0.0305 m;
    padInnerrear_5.z2 = ((az + 0.072 m * cos(-35 deg)) - az);
    padInnerrear_5.radius = 0.012 m;
    padInnerrear_5.material = "Brass";
    append padInnerrear_5.solid to parts;
    module Bicycle.library.Ball hoseBanjorear_6;
    hoseBanjorear_6.x = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    hoseBanjorear_6.y = -0.0695 m;
    hoseBanjorear_6.z = ((az + 0.072 m * cos(-35 deg)) - az);
    hoseBanjorear_6.radius = 0.0065 m;
    hoseBanjorear_6.material = "Rubber";
    append hoseBanjorear_6.solid to parts;
    module Bicycle.library.Strut caliperAdapterrear_7;
    caliperAdapterrear_7.x1 = ((0 m + 0.072 m * sin(-35 deg)) - 0 m);
    caliperAdapterrear_7.y1 = -0.062 m;
    caliperAdapterrear_7.z1 = ((az + 0.072 m * cos(-35 deg)) - az);
    caliperAdapterrear_7.x2 = ((0 m - 0.006 m) - 0 m);
    caliperAdapterrear_7.y2 = -0.071 m;
    caliperAdapterrear_7.z2 = ((az + 0.011 m) - az);
    caliperAdapterrear_7.radius = 0.005 m;
    caliperAdapterrear_7.material = "Aluminium 6061";
    append caliperAdapterrear_7.solid to parts;
  }
}
