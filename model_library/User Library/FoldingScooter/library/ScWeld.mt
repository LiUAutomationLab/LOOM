MT ScWeld {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A fillet weld that can be reused anywhere: give the seam by its two end points and, for each of the two surfaces it joins, the direction that surface lies in away from the seam. The weld is count beads of length segment, one every pitch from the seam's start (count 1 with segment as long as the seam is a continuous weld). size is the leg length, process the welding process. The beads are separate solids carrying Weld size, Weld length and Process, so they total in the weld table. One line per joint replaces the seam line, the two side points and the weld module."; }
  methodSignature {
    value Length x1 source configuration.x1; value Length y1 source configuration.y1; value Length z1 source configuration.z1;
    value Length x2 source configuration.x2; value Length y2 source configuration.y2; value Length z2 source configuration.z2;
    value Real ax source configuration.ax; value Real ay source configuration.ay; value Real az source configuration.az;
    value Real bx source configuration.bx; value Real by source configuration.by; value Real bz source configuration.bz;
    value Length size source configuration.size;
    value Length segment source configuration.segment;
    value Length pitch source configuration.pitch;
    value Integer count source configuration.count;
    value String process source configuration.process;
    value String material source configuration.material;
    output List<Solid> beads source algorithm.beads;
  }
  configuration {
    parameter Length x1 default 0 m; parameter Length y1 default 0 m; parameter Length z1 default 0 m;
    parameter Length x2 default 0.03 m; parameter Length y2 default 0 m; parameter Length z2 default 0 m;
    parameter Real ax default 0; parameter Real ay default 1; parameter Real az default 0;
    parameter Real bx default 0; parameter Real by default 0; parameter Real bz default 1;
    parameter Length size domain [0.0005 m,0.02 m] default 0.003 m;
    parameter Length segment domain [0.001 m,2 m] default 0.006 m;
    parameter Length pitch domain [0.001 m,2 m] default 0.008 m;
    parameter Integer count domain [1,200] default 3;
    parameter String process default "MIG";
    parameter String material default "Steel";
  }
  algorithm {
    let List<Solid> beads = [];
    let Length reach = 0.01 m;
    module Geometry.Points.PointXYZ seamA;
    seamA.x = inputs.x1;
    seamA.y = inputs.y1;
    seamA.z = inputs.z1;
    module Geometry.Points.PointXYZ seamB;
    seamB.x = inputs.x2;
    seamB.y = inputs.y2;
    seamB.z = inputs.z2;
    module Geometry.Curves.TwoPointLine seam; seam.startPoint = seamA.point; seam.endPoint = seamB.point;
    module Geometry.Points.PointXYZ onA;
    onA.x = (inputs.x1 + inputs.x2) / 2 + inputs.ax * reach;
    onA.y = (inputs.y1 + inputs.y2) / 2 + inputs.ay * reach;
    onA.z = (inputs.z1 + inputs.z2) / 2 + inputs.az * reach;
    module Geometry.Points.PointXYZ onB;
    onB.x = (inputs.x1 + inputs.x2) / 2 + inputs.bx * reach;
    onB.y = (inputs.y1 + inputs.y2) / 2 + inputs.by * reach;
    onB.z = (inputs.z1 + inputs.z2) / 2 + inputs.bz * reach;
    module Geometry.Weldments.IntermittentWeld run;
    run.path = seam.line;
    run.sideA = onA.point;
    run.sideB = onB.point;
    run.size = inputs.size;
    run.segment = inputs.segment;
    run.pitch = inputs.pitch;
    run.count = inputs.count;
    run.process = inputs.process;
    run.material = inputs.material;
    for each bead in run.beads { append bead to beads; }
  }
}
