MT HumanArm {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "An adult's right arm on a torso, for Simulation > Motion: seven joints with the normal ranges of motion (shoulder flexion, abduction and rotation, elbow flexion, forearm pronation, wrist flexion and deviation). Segments are tapered solids sized so their masses are de Leva's (1996) for a 75 kg man at 1100 kg/m3: upper arm 2.03 kg, forearm 1.22 kg, hand 0.46 kg. Metres; x forward, y to the left, z up; the arm hangs at the side with the palm facing the body when every angle is zero. The torso, head and left arm are the fixed base."; }
  methodSignature {
    values configuration;
    output List<Solid> body source algorithm.body;
    output List<Solid> rightArm source algorithm.sf.posed;
  }
  configuration {
    // Joint angles, declared from the shoulder outwards: the three shoulder angles act in this order (flexion, then abduction, then rotation).
    parameter Angle shoulderFlexion domain [-50 deg,180 deg] default 0 deg;     // raise forwards; negative is extension, backwards
    parameter Angle shoulderAbduction domain [-30 deg,180 deg] default 0 deg;   // raise out to the side; negative crosses in front of the body
    parameter Angle shoulderRotation domain [-90 deg,70 deg] default 0 deg;     // internal (+) and external (-) rotation about the upper arm
    parameter Angle elbowFlexion domain [0 deg,145 deg] default 0 deg;
    parameter Angle forearmPronation domain [-80 deg,80 deg] default 0 deg;     // + turns the palm backwards (pronation), - forwards (supination)
    parameter Angle wristFlexion domain [-70 deg,80 deg] default 0 deg;         // + bends the palm towards the forearm, - extension
    parameter Angle wristDeviation domain [-20 deg,30 deg] default 0 deg;       // + towards the little finger (ulnar), - towards the thumb (radial)
  }
  algorithm {
    // Joint centres of the right arm: shoulder, elbow and wrist (de Leva segment lengths 0.282 m and 0.269 m).
    module Geometry.Points.PointXYZ sh;
    sh.x = 0 m;
    sh.y = -0.19 m;
    sh.z = 1.42 m;
    module Geometry.Points.PointXYZ el;
    el.x = 0 m;
    el.y = -0.19 m;
    el.z = 1.138 m;
    module Geometry.Points.PointXYZ wr;
    wr.x = 0 m;
    wr.y = -0.19 m;
    wr.z = 0.869 m;

    // Segments. Volumes at 1100 kg/m3 give the de Leva masses; the hand is the palm and fingers together, 0.19 m long.
    module Geometry.Curves.TwoPointLine upperAxis; upperAxis.startPoint = sh.point; upperAxis.endPoint = el.point;
    module Geometry.Solids.Cone upperShape;
    upperShape.axis = upperAxis.line;
    upperShape.radiusStart = 0.050 m;
    upperShape.radiusEnd = 0.041 m;
    module Geometry.Operations.AssignMaterial upperArm;
    upperArm.solid = upperShape.solid;
    upperArm.material = "Human tissue";
    module Geometry.Curves.TwoPointLine foreAxis; foreAxis.startPoint = el.point; foreAxis.endPoint = wr.point;
    module Geometry.Solids.Cone foreShape;
    foreShape.axis = foreAxis.line;
    foreShape.radiusStart = 0.043 m;
    foreShape.radiusEnd = 0.029 m;
    module Geometry.Operations.AssignMaterial forearm;
    forearm.solid = foreShape.solid;
    forearm.material = "Human tissue";
    module Geometry.Points.PointXYZ handCorner;
    handCorner.x = -0.0425 m;
    handCorner.y = -0.203 m;
    handCorner.z = 0.679 m;
    module Geometry.Solids.Box handShape;
    handShape.corner = handCorner.point;
    handShape.sizeX = 0.085 m;
    handShape.sizeY = 0.026 m;
    handShape.sizeZ = 0.19 m;
    module Geometry.Operations.AssignMaterial hand; hand.solid = handShape.solid; hand.material = "Human tissue";

    // Joint axes where they stand with every angle at zero, each pointing so that a positive angle moves the arm as named above.
    module Geometry.Points.PointXYZ shR;
    shR.x = 0 m;
    shR.y = -1.19 m;
    shR.z = 1.42 m;
    module Geometry.Curves.TwoPointLine flexAxis; flexAxis.startPoint = sh.point; flexAxis.endPoint = shR.point;
    module Geometry.Points.PointXYZ shB;
    shB.x = -1 m;
    shB.y = -0.19 m;
    shB.z = 1.42 m;
    module Geometry.Curves.TwoPointLine abdAxis; abdAxis.startPoint = sh.point; abdAxis.endPoint = shB.point;
    module Geometry.Curves.TwoPointLine rotAxis; rotAxis.startPoint = el.point; rotAxis.endPoint = sh.point;
    module Geometry.Points.PointXYZ elR;
    elR.x = 0 m;
    elR.y = -1.19 m;
    elR.z = 1.138 m;
    module Geometry.Curves.TwoPointLine elbowAxis; elbowAxis.startPoint = el.point; elbowAxis.endPoint = elR.point;
    module Geometry.Curves.TwoPointLine pronAxis; pronAxis.startPoint = wr.point; pronAxis.endPoint = el.point;
    module Geometry.Points.PointXYZ wrF;
    wrF.x = 1 m;
    wrF.y = -0.19 m;
    wrF.z = 0.869 m;
    module Geometry.Curves.TwoPointLine wristFlexAxis;
    wristFlexAxis.startPoint = wr.point;
    wristFlexAxis.endPoint = wrF.point;
    module Geometry.Points.PointXYZ wrL;
    wrL.x = 0 m;
    wrL.y = 0.81 m;
    wrL.z = 0.869 m;
    module Geometry.Curves.TwoPointLine wristDevAxis;
    wristDevAxis.startPoint = wr.point;
    wristDevAxis.endPoint = wrL.point;

    // The chain, from the fingertips in to the shoulder: each joint turns its own segment with everything beyond it.
    module Geometry.Joints.RotateJoint wd;
    wd.solids = [hand.solid];
    wd.axis = wristDevAxis.line;
    wd.angle = inputs.wristDeviation;
    module Geometry.Joints.RotateJoint wf;
    wf.solids = [];
    wf.carried = wd.posed;
    wf.axis = wristFlexAxis.line;
    wf.angle = inputs.wristFlexion;
    module Geometry.Joints.RotateJoint pr;
    pr.solids = [forearm.solid];
    pr.carried = wf.posed;
    pr.axis = pronAxis.line;
    pr.angle = inputs.forearmPronation;
    module Geometry.Joints.RotateJoint eb;
    eb.solids = [];
    eb.carried = pr.posed;
    eb.axis = elbowAxis.line;
    eb.angle = inputs.elbowFlexion;
    module Geometry.Joints.RotateJoint sr;
    sr.solids = [upperArm.solid];
    sr.carried = eb.posed;
    sr.axis = rotAxis.line;
    sr.angle = inputs.shoulderRotation;
    module Geometry.Joints.RotateJoint sa;
    sa.solids = [];
    sa.carried = sr.posed;
    sa.axis = abdAxis.line;
    sa.angle = inputs.shoulderAbduction;
    module Geometry.Joints.RotateJoint sf;
    sf.solids = [];
    sf.carried = sa.posed;
    sf.axis = flexAxis.line;
    sf.angle = inputs.shoulderFlexion;

    // The fixed base: torso, neck, head and the left arm hanging at the side.
    module Geometry.Points.PointXYZ torsoCorner;
    torsoCorner.x = -0.11 m;
    torsoCorner.y = -0.14 m;
    torsoCorner.z = 1.0 m;
    module Geometry.Solids.Box torsoShape;
    torsoShape.corner = torsoCorner.point;
    torsoShape.sizeX = 0.22 m;
    torsoShape.sizeY = 0.28 m;
    torsoShape.sizeZ = 0.45 m;
    module Geometry.Operations.AssignMaterial torso; torso.solid = torsoShape.solid; torso.material = "Human tissue";
    module Geometry.Points.PointXYZ neckLow;
    neckLow.x = 0 m;
    neckLow.y = 0 m;
    neckLow.z = 1.45 m;
    module Geometry.Points.PointXYZ neckHigh;
    neckHigh.x = 0 m;
    neckHigh.y = 0 m;
    neckHigh.z = 1.53 m;
    module Geometry.Curves.TwoPointLine neckAxis;
    neckAxis.startPoint = neckLow.point;
    neckAxis.endPoint = neckHigh.point;
    module Geometry.Solids.Cylinder neckShape; neckShape.axis = neckAxis.line; neckShape.radius = 0.055 m;
    module Geometry.Operations.AssignMaterial neck; neck.solid = neckShape.solid; neck.material = "Human tissue";
    module Geometry.Points.PointXYZ headCentre;
    headCentre.x = 0.01 m;
    headCentre.y = 0 m;
    headCentre.z = 1.63 m;
    module Geometry.Solids.Sphere headShape; headShape.center = headCentre.point; headShape.radius = 0.1 m;
    module Geometry.Operations.AssignMaterial head; head.solid = headShape.solid; head.material = "Human tissue";
    module Geometry.Points.PointXYZ lsh;
    lsh.x = 0 m;
    lsh.y = 0.19 m;
    lsh.z = 1.42 m;
    module Geometry.Points.PointXYZ lel;
    lel.x = 0 m;
    lel.y = 0.19 m;
    lel.z = 1.138 m;
    module Geometry.Points.PointXYZ lwr;
    lwr.x = 0 m;
    lwr.y = 0.19 m;
    lwr.z = 0.869 m;
    module Geometry.Curves.TwoPointLine lUpperAxis; lUpperAxis.startPoint = lsh.point; lUpperAxis.endPoint = lel.point;
    module Geometry.Solids.Cone lUpperShape;
    lUpperShape.axis = lUpperAxis.line;
    lUpperShape.radiusStart = 0.050 m;
    lUpperShape.radiusEnd = 0.041 m;
    module Geometry.Operations.AssignMaterial leftUpperArm;
    leftUpperArm.solid = lUpperShape.solid;
    leftUpperArm.material = "Human tissue";
    module Geometry.Curves.TwoPointLine lForeAxis; lForeAxis.startPoint = lel.point; lForeAxis.endPoint = lwr.point;
    module Geometry.Solids.Cone lForeShape;
    lForeShape.axis = lForeAxis.line;
    lForeShape.radiusStart = 0.043 m;
    lForeShape.radiusEnd = 0.029 m;
    module Geometry.Operations.AssignMaterial leftForearm;
    leftForearm.solid = lForeShape.solid;
    leftForearm.material = "Human tissue";
    module Geometry.Points.PointXYZ lHandCorner;
    lHandCorner.x = -0.0425 m;
    lHandCorner.y = 0.177 m;
    lHandCorner.z = 0.679 m;
    module Geometry.Solids.Box lHandShape;
    lHandShape.corner = lHandCorner.point;
    lHandShape.sizeX = 0.085 m;
    lHandShape.sizeY = 0.026 m;
    lHandShape.sizeZ = 0.19 m;
    module Geometry.Operations.AssignMaterial leftHand;
    leftHand.solid = lHandShape.solid;
    leftHand.material = "Human tissue";
    let List<Solid> body = [torso.solid, neck.solid, head.solid, leftUpperArm.solid, leftForearm.solid, leftHand.solid];
  }
}
