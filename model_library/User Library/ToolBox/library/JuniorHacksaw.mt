MT JuniorHacksaw {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A junior hacksaw lying flat on its handle, the rod 7.55 mm above the plane z = 0: the frame is one 6 mm steel rod bent into the bow, the handle and the hook that tensions the blade (Pipe along a Rounded polyline), the blade is a thin strip with 64 teeth drawn in one sketch, held in a slit at each end of the frame (the frame is cut by the blade), and a plastic grip covers the handle. The blade lies on the line y = 0 from x = -4 to 156 mm, teeth towards -Y. Three bodies: frame, blade and grip."; }
  methodSignature {
    value String gripMaterial source configuration.gripMaterial;
    output Solid frame source algorithm.frameTagged.solid;
    output Solid blade source algorithm.bladeTagged.solid;
    output Solid grip source algorithm.gripTagged.solid;
  }
  configuration {
    parameter String gripMaterial default "Cellulose Acetate #1f5aa8";
  }
  algorithm {
    let Length zc = 7.55 mm;
    // frame: front leg, bow, handle, and the hook back up to the blade
    module Geometry.Points.PointXYZ f0;
    f0.x = 0 mm;
    f0.y = -5 mm;
    f0.z = zc;
    module Geometry.Points.PointXYZ f1;
    f1.x = 0 mm;
    f1.y = 58 mm;
    f1.z = zc;
    module Geometry.Points.PointXYZ f2;
    f2.x = 160 mm;
    f2.y = 58 mm;
    f2.z = zc;
    module Geometry.Points.PointXYZ f3;
    f3.x = 188 mm;
    f3.y = -38 mm;
    f3.z = zc;
    module Geometry.Points.PointXYZ f4;
    f4.x = 160 mm;
    f4.y = -30 mm;
    f4.z = zc;
    module Geometry.Points.PointXYZ f5;
    f5.x = 150 mm;
    f5.y = 1 mm;
    f5.z = zc;
    module Geometry.Curves.RoundedPolyline framePath;
    framePath.points = [f0.point, f1.point, f2.point, f3.point, f4.point, f5.point];
    framePath.radius = 8 mm;
    module Geometry.Solids.PipeAlongCurve frameRod;
    frameRod.path = framePath.curve;
    frameRod.radius = 3 mm;

    // blade: 64 teeth of 2.5 mm pitch along the lower edge
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Planes.OffsetPlane bladePlane;
    bladePlane.plane = ground.plane;
    bladePlane.distance = zc;
    module Geometry.Sketches.Sketch bladeOutline;
    bladeOutline.plane = bladePlane.plane;
    bladeOutline.entities = [
      "point t0 -4mm 3mm",
      "point t1 156mm 3mm",
      "point t2 156mm -2mm",
      "point t3 154.75mm -3mm",
      "point t4 153.5mm -2mm",
      "point t5 152.25mm -3mm",
      "point t6 151mm -2mm",
      "point t7 149.75mm -3mm",
      "point t8 148.5mm -2mm",
      "point t9 147.25mm -3mm",
      "point t10 146mm -2mm",
      "point t11 144.75mm -3mm",
      "point t12 143.5mm -2mm",
      "point t13 142.25mm -3mm",
      "point t14 141mm -2mm",
      "point t15 139.75mm -3mm",
      "point t16 138.5mm -2mm",
      "point t17 137.25mm -3mm",
      "point t18 136mm -2mm",
      "point t19 134.75mm -3mm",
      "point t20 133.5mm -2mm",
      "point t21 132.25mm -3mm",
      "point t22 131mm -2mm",
      "point t23 129.75mm -3mm",
      "point t24 128.5mm -2mm",
      "point t25 127.25mm -3mm",
      "point t26 126mm -2mm",
      "point t27 124.75mm -3mm",
      "point t28 123.5mm -2mm",
      "point t29 122.25mm -3mm",
      "point t30 121mm -2mm",
      "point t31 119.75mm -3mm",
      "point t32 118.5mm -2mm",
      "point t33 117.25mm -3mm",
      "point t34 116mm -2mm",
      "point t35 114.75mm -3mm",
      "point t36 113.5mm -2mm",
      "point t37 112.25mm -3mm",
      "point t38 111mm -2mm",
      "point t39 109.75mm -3mm",
      "point t40 108.5mm -2mm",
      "point t41 107.25mm -3mm",
      "point t42 106mm -2mm",
      "point t43 104.75mm -3mm",
      "point t44 103.5mm -2mm",
      "point t45 102.25mm -3mm",
      "point t46 101mm -2mm",
      "point t47 99.75mm -3mm",
      "point t48 98.5mm -2mm",
      "point t49 97.25mm -3mm",
      "point t50 96mm -2mm",
      "point t51 94.75mm -3mm",
      "point t52 93.5mm -2mm",
      "point t53 92.25mm -3mm",
      "point t54 91mm -2mm",
      "point t55 89.75mm -3mm",
      "point t56 88.5mm -2mm",
      "point t57 87.25mm -3mm",
      "point t58 86mm -2mm",
      "point t59 84.75mm -3mm",
      "point t60 83.5mm -2mm",
      "point t61 82.25mm -3mm",
      "point t62 81mm -2mm",
      "point t63 79.75mm -3mm",
      "point t64 78.5mm -2mm",
      "point t65 77.25mm -3mm",
      "point t66 76mm -2mm",
      "point t67 74.75mm -3mm",
      "point t68 73.5mm -2mm",
      "point t69 72.25mm -3mm",
      "point t70 71mm -2mm",
      "point t71 69.75mm -3mm",
      "point t72 68.5mm -2mm",
      "point t73 67.25mm -3mm",
      "point t74 66mm -2mm",
      "point t75 64.75mm -3mm",
      "point t76 63.5mm -2mm",
      "point t77 62.25mm -3mm",
      "point t78 61mm -2mm",
      "point t79 59.75mm -3mm",
      "point t80 58.5mm -2mm",
      "point t81 57.25mm -3mm",
      "point t82 56mm -2mm",
      "point t83 54.75mm -3mm",
      "point t84 53.5mm -2mm",
      "point t85 52.25mm -3mm",
      "point t86 51mm -2mm",
      "point t87 49.75mm -3mm",
      "point t88 48.5mm -2mm",
      "point t89 47.25mm -3mm",
      "point t90 46mm -2mm",
      "point t91 44.75mm -3mm",
      "point t92 43.5mm -2mm",
      "point t93 42.25mm -3mm",
      "point t94 41mm -2mm",
      "point t95 39.75mm -3mm",
      "point t96 38.5mm -2mm",
      "point t97 37.25mm -3mm",
      "point t98 36mm -2mm",
      "point t99 34.75mm -3mm",
      "point t100 33.5mm -2mm",
      "point t101 32.25mm -3mm",
      "point t102 31mm -2mm",
      "point t103 29.75mm -3mm",
      "point t104 28.5mm -2mm",
      "point t105 27.25mm -3mm",
      "point t106 26mm -2mm",
      "point t107 24.75mm -3mm",
      "point t108 23.5mm -2mm",
      "point t109 22.25mm -3mm",
      "point t110 21mm -2mm",
      "point t111 19.75mm -3mm",
      "point t112 18.5mm -2mm",
      "point t113 17.25mm -3mm",
      "point t114 16mm -2mm",
      "point t115 14.75mm -3mm",
      "point t116 13.5mm -2mm",
      "point t117 12.25mm -3mm",
      "point t118 11mm -2mm",
      "point t119 9.75mm -3mm",
      "point t120 8.5mm -2mm",
      "point t121 7.25mm -3mm",
      "point t122 6mm -2mm",
      "point t123 4.75mm -3mm",
      "point t124 3.5mm -2mm",
      "point t125 2.25mm -3mm",
      "point t126 1mm -2mm",
      "point t127 -0.25mm -3mm",
      "point t128 -1.5mm -2mm",
      "point t129 -2.75mm -3mm",
      "point t130 -4mm -2mm",
      "line e0 t0 t1",
      "line e1 t1 t2",
      "line e2 t2 t3",
      "line e3 t3 t4",
      "line e4 t4 t5",
      "line e5 t5 t6",
      "line e6 t6 t7",
      "line e7 t7 t8",
      "line e8 t8 t9",
      "line e9 t9 t10",
      "line e10 t10 t11",
      "line e11 t11 t12",
      "line e12 t12 t13",
      "line e13 t13 t14",
      "line e14 t14 t15",
      "line e15 t15 t16",
      "line e16 t16 t17",
      "line e17 t17 t18",
      "line e18 t18 t19",
      "line e19 t19 t20",
      "line e20 t20 t21",
      "line e21 t21 t22",
      "line e22 t22 t23",
      "line e23 t23 t24",
      "line e24 t24 t25",
      "line e25 t25 t26",
      "line e26 t26 t27",
      "line e27 t27 t28",
      "line e28 t28 t29",
      "line e29 t29 t30",
      "line e30 t30 t31",
      "line e31 t31 t32",
      "line e32 t32 t33",
      "line e33 t33 t34",
      "line e34 t34 t35",
      "line e35 t35 t36",
      "line e36 t36 t37",
      "line e37 t37 t38",
      "line e38 t38 t39",
      "line e39 t39 t40",
      "line e40 t40 t41",
      "line e41 t41 t42",
      "line e42 t42 t43",
      "line e43 t43 t44",
      "line e44 t44 t45",
      "line e45 t45 t46",
      "line e46 t46 t47",
      "line e47 t47 t48",
      "line e48 t48 t49",
      "line e49 t49 t50",
      "line e50 t50 t51",
      "line e51 t51 t52",
      "line e52 t52 t53",
      "line e53 t53 t54",
      "line e54 t54 t55",
      "line e55 t55 t56",
      "line e56 t56 t57",
      "line e57 t57 t58",
      "line e58 t58 t59",
      "line e59 t59 t60",
      "line e60 t60 t61",
      "line e61 t61 t62",
      "line e62 t62 t63",
      "line e63 t63 t64",
      "line e64 t64 t65",
      "line e65 t65 t66",
      "line e66 t66 t67",
      "line e67 t67 t68",
      "line e68 t68 t69",
      "line e69 t69 t70",
      "line e70 t70 t71",
      "line e71 t71 t72",
      "line e72 t72 t73",
      "line e73 t73 t74",
      "line e74 t74 t75",
      "line e75 t75 t76",
      "line e76 t76 t77",
      "line e77 t77 t78",
      "line e78 t78 t79",
      "line e79 t79 t80",
      "line e80 t80 t81",
      "line e81 t81 t82",
      "line e82 t82 t83",
      "line e83 t83 t84",
      "line e84 t84 t85",
      "line e85 t85 t86",
      "line e86 t86 t87",
      "line e87 t87 t88",
      "line e88 t88 t89",
      "line e89 t89 t90",
      "line e90 t90 t91",
      "line e91 t91 t92",
      "line e92 t92 t93",
      "line e93 t93 t94",
      "line e94 t94 t95",
      "line e95 t95 t96",
      "line e96 t96 t97",
      "line e97 t97 t98",
      "line e98 t98 t99",
      "line e99 t99 t100",
      "line e100 t100 t101",
      "line e101 t101 t102",
      "line e102 t102 t103",
      "line e103 t103 t104",
      "line e104 t104 t105",
      "line e105 t105 t106",
      "line e106 t106 t107",
      "line e107 t107 t108",
      "line e108 t108 t109",
      "line e109 t109 t110",
      "line e110 t110 t111",
      "line e111 t111 t112",
      "line e112 t112 t113",
      "line e113 t113 t114",
      "line e114 t114 t115",
      "line e115 t115 t116",
      "line e116 t116 t117",
      "line e117 t117 t118",
      "line e118 t118 t119",
      "line e119 t119 t120",
      "line e120 t120 t121",
      "line e121 t121 t122",
      "line e122 t122 t123",
      "line e123 t123 t124",
      "line e124 t124 t125",
      "line e125 t125 t126",
      "line e126 t126 t127",
      "line e127 t127 t128",
      "line e128 t128 t129",
      "line e129 t129 t130",
      "line e130 t130 t0"
    ];
    module Geometry.Solids.ExtrudeSymmetric bladeStrip;
    bladeStrip.profile = bladeOutline.profile;
    bladeStrip.plane = bladeOutline.plane;
    bladeStrip.distance = 0.6 mm;
    module Geometry.Boolean.BooleanDifference frameSlit;
    frameSlit.target = frameRod.solid; frameSlit.tool = bladeStrip.solid;

    // grip: a sleeve on the straight part of the handle
    module ToolBox.library.TbRod gripBlank;
    gripBlank.x1 = 163.36 mm; gripBlank.y1 = 46.48 mm; gripBlank.z1 = zc;
    gripBlank.x2 = 182.4 mm; gripBlank.y2 = -18.8 mm; gripBlank.z2 = zc;
    gripBlank.radius = 7.5 mm;
    module Geometry.Operations.FilletEdges gripRound;
    gripRound.solid = gripBlank.solid; gripRound.radius = 2.5 mm; gripRound.selector = "circular";
    module Geometry.Boolean.BooleanDifference gripSleeve;
    gripSleeve.target = gripRound.solid; gripSleeve.tool = frameRod.solid;

    module Geometry.Operations.AssignMaterial frameTagged;
    frameTagged.solid = frameSlit.solid; frameTagged.material = "Steel 4140 #c9cdd2";
    module Geometry.Operations.AssignMaterial bladeTagged;
    bladeTagged.solid = bladeStrip.solid; bladeTagged.material = "Steel 4140 #26282b";
    module Geometry.Operations.AssignMaterial gripTagged;
    gripTagged.solid = gripSleeve.solid; gripTagged.material = inputs.gripMaterial;
  }
}
