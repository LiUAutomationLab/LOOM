MT ClawHammer {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 16 oz claw hammer lying on its side on the plane z = 0, handle along +X from the origin, the striking face towards +Y and the claw towards -Y. The head is one forged body: a rounded eye block (Fillet), a poll with a neck, a bell and a bevelled round face (Revolve of a spline section), and a curved claw that thins to its tip (sketch of two splines) split by a V slot. The handle is two lofts through oval sections: a hickory shaft that passes through the eye, and a rubber grip with a swelled end. Three bodies."; }
  methodSignature {
    output Solid head source algorithm.headTagged.solid;
    output Solid shaft source algorithm.shaftTagged.solid;
    output Solid grip source algorithm.gripTagged.solid;
  }
  configuration { }
  algorithm {
    // the tool is symmetric about the level plane z = 14.5 mm, and rests on the flat cheek of its head
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Planes.OffsetPlane midPlane;
    midPlane.plane = ground.plane;
    midPlane.distance = 14.5 mm;
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";

    // handle: oval sections on planes across the handle, lofted
    module Geometry.Planes.OffsetPlane gripPlane_0;
    gripPlane_0.plane = side.plane;
    gripPlane_0.distance = 0 mm;
    module Geometry.Sketches.Sketch gripOval_0;
    gripOval_0.plane = gripPlane_0.plane;
    gripOval_0.entities = [
      "point e0 14mm 14.5mm",
      "point e1 12.934mm 18.135mm",
      "point e2 9.899mm 21.218mm",
      "point e3 5.358mm 23.277mm",
      "point e4 0mm 24mm",
      "point e5 -5.358mm 23.277mm",
      "point e6 -9.899mm 21.218mm",
      "point e7 -12.934mm 18.135mm",
      "point e8 -14mm 14.5mm",
      "point e9 -12.934mm 10.865mm",
      "point e10 -9.899mm 7.782mm",
      "point e11 -5.358mm 5.723mm",
      "point e12 0mm 5mm",
      "point e13 5.358mm 5.723mm",
      "point e14 9.899mm 7.782mm",
      "point e15 12.934mm 10.865mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_1;
    gripPlane_1.plane = side.plane;
    gripPlane_1.distance = 2.5 mm;
    module Geometry.Sketches.Sketch gripOval_1;
    gripOval_1.plane = gripPlane_1.plane;
    gripOval_1.entities = [
      "point e0 17mm 14.5mm",
      "point e1 15.706mm 19.092mm",
      "point e2 12.021mm 22.985mm",
      "point e3 6.506mm 25.587mm",
      "point e4 0mm 26.5mm",
      "point e5 -6.506mm 25.587mm",
      "point e6 -12.021mm 22.985mm",
      "point e7 -15.706mm 19.092mm",
      "point e8 -17mm 14.5mm",
      "point e9 -15.706mm 9.908mm",
      "point e10 -12.021mm 6.015mm",
      "point e11 -6.506mm 3.413mm",
      "point e12 0mm 2.5mm",
      "point e13 6.506mm 3.413mm",
      "point e14 12.021mm 6.015mm",
      "point e15 15.706mm 9.908mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_2;
    gripPlane_2.plane = side.plane;
    gripPlane_2.distance = 14 mm;
    module Geometry.Sketches.Sketch gripOval_2;
    gripOval_2.plane = gripPlane_2.plane;
    gripOval_2.entities = [
      "point e0 18.5mm 14.5mm",
      "point e1 17.092mm 19.475mm",
      "point e2 13.081mm 23.692mm",
      "point e3 7.08mm 26.51mm",
      "point e4 0mm 27.5mm",
      "point e5 -7.08mm 26.51mm",
      "point e6 -13.081mm 23.692mm",
      "point e7 -17.092mm 19.475mm",
      "point e8 -18.5mm 14.5mm",
      "point e9 -17.092mm 9.525mm",
      "point e10 -13.081mm 5.308mm",
      "point e11 -7.08mm 2.49mm",
      "point e12 0mm 1.5mm",
      "point e13 7.08mm 2.49mm",
      "point e14 13.081mm 5.308mm",
      "point e15 17.092mm 9.525mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_3;
    gripPlane_3.plane = side.plane;
    gripPlane_3.distance = 34 mm;
    module Geometry.Sketches.Sketch gripOval_3;
    gripOval_3.plane = gripPlane_3.plane;
    gripOval_3.entities = [
      "point e0 16.5mm 14.5mm",
      "point e1 15.244mm 19.092mm",
      "point e2 11.667mm 22.985mm",
      "point e3 6.314mm 25.587mm",
      "point e4 0mm 26.5mm",
      "point e5 -6.314mm 25.587mm",
      "point e6 -11.667mm 22.985mm",
      "point e7 -15.244mm 19.092mm",
      "point e8 -16.5mm 14.5mm",
      "point e9 -15.244mm 9.908mm",
      "point e10 -11.667mm 6.015mm",
      "point e11 -6.314mm 3.413mm",
      "point e12 0mm 2.5mm",
      "point e13 6.314mm 3.413mm",
      "point e14 11.667mm 6.015mm",
      "point e15 15.244mm 9.908mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_4;
    gripPlane_4.plane = side.plane;
    gripPlane_4.distance = 58 mm;
    module Geometry.Sketches.Sketch gripOval_4;
    gripOval_4.plane = gripPlane_4.plane;
    gripOval_4.entities = [
      "point e0 17.5mm 14.5mm",
      "point e1 16.168mm 19.322mm",
      "point e2 12.374mm 23.41mm",
      "point e3 6.697mm 26.141mm",
      "point e4 0mm 27.1mm",
      "point e5 -6.697mm 26.141mm",
      "point e6 -12.374mm 23.41mm",
      "point e7 -16.168mm 19.322mm",
      "point e8 -17.5mm 14.5mm",
      "point e9 -16.168mm 9.678mm",
      "point e10 -12.374mm 5.59mm",
      "point e11 -6.697mm 2.859mm",
      "point e12 0mm 1.9mm",
      "point e13 6.697mm 2.859mm",
      "point e14 12.374mm 5.59mm",
      "point e15 16.168mm 9.678mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_5;
    gripPlane_5.plane = side.plane;
    gripPlane_5.distance = 82 mm;
    module Geometry.Sketches.Sketch gripOval_5;
    gripOval_5.plane = gripPlane_5.plane;
    gripOval_5.entities = [
      "point e0 16mm 14.5mm",
      "point e1 14.782mm 18.939mm",
      "point e2 11.314mm 22.702mm",
      "point e3 6.123mm 25.217mm",
      "point e4 0mm 26.1mm",
      "point e5 -6.123mm 25.217mm",
      "point e6 -11.314mm 22.702mm",
      "point e7 -14.782mm 18.939mm",
      "point e8 -16mm 14.5mm",
      "point e9 -14.782mm 10.061mm",
      "point e10 -11.314mm 6.298mm",
      "point e11 -6.123mm 3.783mm",
      "point e12 0mm 2.9mm",
      "point e13 6.123mm 3.783mm",
      "point e14 11.314mm 6.298mm",
      "point e15 14.782mm 10.061mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_6;
    gripPlane_6.plane = side.plane;
    gripPlane_6.distance = 104 mm;
    module Geometry.Sketches.Sketch gripOval_6;
    gripOval_6.plane = gripPlane_6.plane;
    gripOval_6.entities = [
      "point e0 16.2mm 14.5mm",
      "point e1 14.967mm 18.939mm",
      "point e2 11.455mm 22.702mm",
      "point e3 6.199mm 25.217mm",
      "point e4 0mm 26.1mm",
      "point e5 -6.199mm 25.217mm",
      "point e6 -11.455mm 22.702mm",
      "point e7 -14.967mm 18.939mm",
      "point e8 -16.2mm 14.5mm",
      "point e9 -14.967mm 10.061mm",
      "point e10 -11.455mm 6.298mm",
      "point e11 -6.199mm 3.783mm",
      "point e12 0mm 2.9mm",
      "point e13 6.199mm 3.783mm",
      "point e14 11.455mm 6.298mm",
      "point e15 14.967mm 10.061mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_7;
    gripPlane_7.plane = side.plane;
    gripPlane_7.distance = 115 mm;
    module Geometry.Sketches.Sketch gripOval_7;
    gripOval_7.plane = gripPlane_7.plane;
    gripOval_7.entities = [
      "point e0 15.5mm 14.5mm",
      "point e1 14.32mm 18.71mm",
      "point e2 10.96mm 22.278mm",
      "point e3 5.932mm 24.663mm",
      "point e4 0mm 25.5mm",
      "point e5 -5.932mm 24.663mm",
      "point e6 -10.96mm 22.278mm",
      "point e7 -14.32mm 18.71mm",
      "point e8 -15.5mm 14.5mm",
      "point e9 -14.32mm 10.29mm",
      "point e10 -10.96mm 6.722mm",
      "point e11 -5.932mm 4.337mm",
      "point e12 0mm 3.5mm",
      "point e13 5.932mm 4.337mm",
      "point e14 10.96mm 6.722mm",
      "point e15 14.32mm 10.29mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane gripPlane_8;
    gripPlane_8.plane = side.plane;
    gripPlane_8.distance = 118 mm;
    module Geometry.Sketches.Sketch gripOval_8;
    gripOval_8.plane = gripPlane_8.plane;
    gripOval_8.entities = [
      "point e0 14.5mm 14.5mm",
      "point e1 13.396mm 18.403mm",
      "point e2 10.253mm 21.712mm",
      "point e3 5.549mm 23.924mm",
      "point e4 0mm 24.7mm",
      "point e5 -5.549mm 23.924mm",
      "point e6 -10.253mm 21.712mm",
      "point e7 -13.396mm 18.403mm",
      "point e8 -14.5mm 14.5mm",
      "point e9 -13.396mm 10.597mm",
      "point e10 -10.253mm 7.288mm",
      "point e11 -5.549mm 5.076mm",
      "point e12 0mm 4.3mm",
      "point e13 5.549mm 5.076mm",
      "point e14 10.253mm 7.288mm",
      "point e15 13.396mm 10.597mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Solids.LoftSketches gripLoft;
    gripLoft.profiles = [gripOval_0.profile, gripOval_1.profile, gripOval_2.profile, gripOval_3.profile, gripOval_4.profile, gripOval_5.profile, gripOval_6.profile, gripOval_7.profile, gripOval_8.profile];
    module Geometry.Planes.OffsetPlane shaftPlane_0;
    shaftPlane_0.plane = side.plane;
    shaftPlane_0.distance = 118 mm;
    module Geometry.Sketches.Sketch shaftOval_0;
    shaftOval_0.plane = shaftPlane_0.plane;
    shaftOval_0.entities = [
      "point e0 13.6mm 14.5mm",
      "point e1 12.565mm 18.097mm",
      "point e2 9.617mm 21.147mm",
      "point e3 5.204mm 23.184mm",
      "point e4 0mm 23.9mm",
      "point e5 -5.204mm 23.184mm",
      "point e6 -9.617mm 21.147mm",
      "point e7 -12.565mm 18.097mm",
      "point e8 -13.6mm 14.5mm",
      "point e9 -12.565mm 10.903mm",
      "point e10 -9.617mm 7.853mm",
      "point e11 -5.204mm 5.816mm",
      "point e12 0mm 5.1mm",
      "point e13 5.204mm 5.816mm",
      "point e14 9.617mm 7.853mm",
      "point e15 12.565mm 10.903mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane shaftPlane_1;
    shaftPlane_1.plane = side.plane;
    shaftPlane_1.distance = 160 mm;
    module Geometry.Sketches.Sketch shaftOval_1;
    shaftOval_1.plane = shaftPlane_1.plane;
    shaftOval_1.entities = [
      "point e0 13mm 14.5mm",
      "point e1 12.01mm 18.021mm",
      "point e2 9.192mm 21.005mm",
      "point e3 4.975mm 23mm",
      "point e4 0mm 23.7mm",
      "point e5 -4.975mm 23mm",
      "point e6 -9.192mm 21.005mm",
      "point e7 -12.01mm 18.021mm",
      "point e8 -13mm 14.5mm",
      "point e9 -12.01mm 10.979mm",
      "point e10 -9.192mm 7.995mm",
      "point e11 -4.975mm 6mm",
      "point e12 0mm 5.3mm",
      "point e13 4.975mm 6mm",
      "point e14 9.192mm 7.995mm",
      "point e15 12.01mm 10.979mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane shaftPlane_2;
    shaftPlane_2.plane = side.plane;
    shaftPlane_2.distance = 210 mm;
    module Geometry.Sketches.Sketch shaftOval_2;
    shaftOval_2.plane = shaftPlane_2.plane;
    shaftOval_2.entities = [
      "point e0 12.5mm 14.5mm",
      "point e1 11.548mm 17.944mm",
      "point e2 8.839mm 20.864mm",
      "point e3 4.784mm 22.815mm",
      "point e4 0mm 23.5mm",
      "point e5 -4.784mm 22.815mm",
      "point e6 -8.839mm 20.864mm",
      "point e7 -11.548mm 17.944mm",
      "point e8 -12.5mm 14.5mm",
      "point e9 -11.548mm 11.056mm",
      "point e10 -8.839mm 8.136mm",
      "point e11 -4.784mm 6.185mm",
      "point e12 0mm 5.5mm",
      "point e13 4.784mm 6.185mm",
      "point e14 8.839mm 8.136mm",
      "point e15 11.548mm 11.056mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane shaftPlane_3;
    shaftPlane_3.plane = side.plane;
    shaftPlane_3.distance = 260 mm;
    module Geometry.Sketches.Sketch shaftOval_3;
    shaftOval_3.plane = shaftPlane_3.plane;
    shaftOval_3.entities = [
      "point e0 12.2mm 14.5mm",
      "point e1 11.271mm 17.906mm",
      "point e2 8.627mm 20.793mm",
      "point e3 4.669mm 22.723mm",
      "point e4 0mm 23.4mm",
      "point e5 -4.669mm 22.723mm",
      "point e6 -8.627mm 20.793mm",
      "point e7 -11.271mm 17.906mm",
      "point e8 -12.2mm 14.5mm",
      "point e9 -11.271mm 11.094mm",
      "point e10 -8.627mm 8.207mm",
      "point e11 -4.669mm 6.277mm",
      "point e12 0mm 5.6mm",
      "point e13 4.669mm 6.277mm",
      "point e14 8.627mm 8.207mm",
      "point e15 11.271mm 11.094mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane shaftPlane_4;
    shaftPlane_4.plane = side.plane;
    shaftPlane_4.distance = 291 mm;
    module Geometry.Sketches.Sketch shaftOval_4;
    shaftOval_4.plane = shaftPlane_4.plane;
    shaftOval_4.entities = [
      "point e0 12mm 14.5mm",
      "point e1 11.087mm 17.868mm",
      "point e2 8.485mm 20.723mm",
      "point e3 4.592mm 22.63mm",
      "point e4 0mm 23.3mm",
      "point e5 -4.592mm 22.63mm",
      "point e6 -8.485mm 20.723mm",
      "point e7 -11.087mm 17.868mm",
      "point e8 -12mm 14.5mm",
      "point e9 -11.087mm 11.132mm",
      "point e10 -8.485mm 8.277mm",
      "point e11 -4.592mm 6.37mm",
      "point e12 0mm 5.7mm",
      "point e13 4.592mm 6.37mm",
      "point e14 8.485mm 8.277mm",
      "point e15 11.087mm 11.132mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Planes.OffsetPlane shaftPlane_5;
    shaftPlane_5.plane = side.plane;
    shaftPlane_5.distance = 322 mm;
    module Geometry.Sketches.Sketch shaftOval_5;
    shaftOval_5.plane = shaftPlane_5.plane;
    shaftOval_5.entities = [
      "point e0 12mm 14.5mm",
      "point e1 11.087mm 17.868mm",
      "point e2 8.485mm 20.723mm",
      "point e3 4.592mm 22.63mm",
      "point e4 0mm 23.3mm",
      "point e5 -4.592mm 22.63mm",
      "point e6 -8.485mm 20.723mm",
      "point e7 -11.087mm 17.868mm",
      "point e8 -12mm 14.5mm",
      "point e9 -11.087mm 11.132mm",
      "point e10 -8.485mm 8.277mm",
      "point e11 -4.592mm 6.37mm",
      "point e12 0mm 5.7mm",
      "point e13 4.592mm 6.37mm",
      "point e14 8.485mm 8.277mm",
      "point e15 11.087mm 11.132mm",
      "spline oval e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11 e12 e13 e14 e15 e0"
    ];
    module Geometry.Solids.LoftSketches shaftLoft;
    shaftLoft.profiles = [shaftOval_0.profile, shaftOval_1.profile, shaftOval_2.profile, shaftOval_3.profile, shaftOval_4.profile, shaftOval_5.profile];

    // head: eye block with every edge rounded
    module Geometry.Points.PointXYZ blockCorner;
    blockCorner.x = 291 mm; blockCorner.y = -17 mm; blockCorner.z = 0 mm;
    module Geometry.Solids.Box blockBox;
    blockBox.corner = blockCorner.point;
    blockBox.sizeX = 28 mm; blockBox.sizeY = 34 mm; blockBox.sizeZ = 29 mm;
    module Geometry.Operations.FilletEdges block;
    block.solid = blockBox.solid;
    block.radius = 3 mm;
    block.selector = "all";

    // poll: neck, bell and bevelled striking face, turned about the head axis
    module Geometry.Sketches.Sketch pollSection;
    pollSection.plane = midPlane.plane;
    pollSection.entities = [
      "point a0 305mm 10mm",
      "point a1 315.5mm 10mm",
      "point a2 314.3mm 20mm",
      "point a3 314mm 25mm",
      "point a4 315mm 30mm",
      "point a5 317.8mm 34.5mm",
      "point a6 319.2mm 38mm",
      "point a7 319.2mm 49mm",
      "point a8 318mm 51mm",
      "point a9 305mm 51mm",
      "line root a0 a1",
      "spline neck a1 a2 a3 a4 a5 a6",
      "line bell a6 a7",
      "line bevel a7 a8",
      "line face a8 a9",
      "line centre a9 a0",
      "axis spin a0 a9"
    ];
    module Geometry.Solids.RevolveProfile poll;
    poll.profile = pollSection.profile;
    poll.axis = pollSection.axis;

    // claw: curves back towards the handle and thins to the tip
    module Geometry.Sketches.Sketch clawOutline;
    clawOutline.plane = midPlane.plane;
    clawOutline.entities = [
      "point o0 318mm -8mm",
      "point o1 318.5mm -26mm",
      "point o2 315mm -48mm",
      "point o3 306mm -68mm",
      "point o4 293mm -84mm",
      "point i4 291mm -82.2mm",
      "point i3 299.5mm -66mm",
      "point i2 304.5mm -48mm",
      "point i1 300mm -31mm",
      "point i0 292mm -14mm",
      "spline back o0 o1 o2 o3 o4",
      "line tip o4 i4",
      "spline belly i4 i3 i2 i1 i0",
      "line root i0 o0"
    ];
    module Geometry.Solids.ExtrudeSymmetric clawBlank;
    clawBlank.profile = clawOutline.profile;
    clawBlank.plane = clawOutline.plane;
    clawBlank.distance = 25 mm;

    module Geometry.Boolean.BooleanUnion blockPoll;
    blockPoll.target = block.solid;
    blockPoll.tool = poll.solid;
    module Geometry.Boolean.BooleanUnion headBlank;
    headBlank.target = blockPoll.solid;
    headBlank.tool = clawBlank.solid;

    // nail slot: a V cut through the claw, seen along the handle
    module Geometry.Planes.OffsetPlane headPlane;
    headPlane.plane = side.plane;
    headPlane.distance = 305 mm;
    module Geometry.Sketches.Sketch slotOutline;
    slotOutline.plane = headPlane.plane;
    slotOutline.entities = [
      "point s0 -40mm 14.5mm",
      "point s1 -95mm 8mm",
      "point s2 -95mm 21mm",
      "line a s0 s1",
      "line b s1 s2",
      "line c s2 s0"
    ];
    module Geometry.Solids.ExtrudeSymmetric slotTool;
    slotTool.profile = slotOutline.profile;
    slotTool.plane = slotOutline.plane;
    slotTool.distance = 80 mm;
    module Geometry.Boolean.BooleanDifference headSlotted;
    headSlotted.target = headBlank.solid;
    headSlotted.tool = slotTool.solid;

    // eye: the shaft is cut out of the head, so the two bodies touch and do not overlap
    module Geometry.Boolean.BooleanDifference headEyed;
    headEyed.target = headSlotted.solid;
    headEyed.tool = shaftLoft.solid;

    module Geometry.Operations.AssignMaterial headTagged;
    headTagged.solid = headEyed.solid;
    headTagged.material = "Steel 1045 #4a4d52";
    module Geometry.Operations.AssignMaterial shaftTagged;
    shaftTagged.solid = shaftLoft.solid;
    shaftTagged.material = "Hickory";
    module Geometry.Operations.AssignMaterial gripTagged;
    gripTagged.solid = gripLoft.solid;
    gripTagged.material = "TPU 95A #1c1d20";
  }
}
