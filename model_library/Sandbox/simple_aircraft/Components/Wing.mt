MT Wing {
  descriptor { version "0.4"; usage Instance; designId "simple_aircraft"; componentId "wing"; savedRevision 33; }
  naturalLanguage { summary "Aircraft imported from external geometry source."; }
  configuration {
    parameter Length translation_x default 2.8 m;
    parameter Length translation_y default 0.0 m;
    parameter Length translation_z default 0.5 m;
    parameter Length positioning_1_length default 0.5 m;
    parameter Angle positioning_1_sweep domain [-80.0 deg, 80.0 deg] default 2.0 deg;
    parameter Angle positioning_1_dihedral domain [-80.0 deg, 80.0 deg] default 0.0 deg;
    parameter Length positioning_2_length default 3.0 m;
    parameter Angle positioning_2_sweep domain [-80.0 deg, 80.0 deg] default 5.0 deg;
    parameter Angle positioning_2_dihedral domain [-80.0 deg, 80.0 deg] default 0.0 deg;
    parameter Length wing_sec1_chord_length default 1.0 m;
    parameter Length wing_sec2_chord_length default 1.0 m;
    parameter Length wing_sec3_chord_length default 0.5 m;
  }
  engineering {
    product product { label "Simple Aircraft"; }
    function provide_fuselage_reference { label "Provide parent aircraft body reference"; }
    function provide_lifting_surface { label "Provide lifting surface geometry"; }
    component fuselage { label "fuselage"; parent product; quantity 1; role "Parent aircraft body reference for imported wing placement."; functions [provide_fuselage_reference]; }
    component wing { label "Wing"; parent fuselage; quantity 1; role "Lifting surface imported from external geometry source."; functions [provide_lifting_surface]; geometry geometryObjects; }
    relationship AttachedTo wing_attached_to_fuselage { from wing; to fuselage; role "Imported parentUID relationship."; }
  }
  geometryObjects {
    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame modelWorld { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    frame CoordinateFrame frame {
      translation [2.8, 0.0, 0.5];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame wing_sec1_frame {
      parent frame;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame wing_sec2_frame {
      parent frame;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame wing_sec3_frame {
      parent frame;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    object Point wing_sec1_leading_point {
      owner wing; label "Wing_Sec1 leading point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec1_upper_point {
      owner wing; label "Wing_Sec1 upper point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec1_trailing_point {
      owner wing; label "Wing_Sec1 trailing point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec1_lower_point {
      owner wing; label "Wing_Sec1 lower point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec2_leading_point {
      owner wing; label "Wing_Sec2 leading point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec2_upper_point {
      owner wing; label "Wing_Sec2 upper point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec2_trailing_point {
      owner wing; label "Wing_Sec2 trailing point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec2_lower_point {
      owner wing; label "Wing_Sec2 lower point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec3_leading_point {
      owner wing; label "Wing_Sec3 leading point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec3_upper_point {
      owner wing; label "Wing_Sec3 upper point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec3_trailing_point {
      owner wing; label "Wing_Sec3 trailing point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point wing_sec3_lower_point {
      owner wing; label "Wing_Sec3 lower point"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec1_leading_to_upper {
      owner wing; label "Wing Wing Sec1 Leading To Upper"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec1_upper_to_trailing {
      owner wing; label "Wing Wing Sec1 Upper To Trailing"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec1_trailing_to_lower {
      owner wing; label "Wing Wing Sec1 Trailing To Lower"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec1_lower_to_leading {
      owner wing; label "Wing Wing Sec1 Lower To Leading"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec2_leading_to_upper {
      owner wing; label "Wing Wing Sec2 Leading To Upper"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec2_upper_to_trailing {
      owner wing; label "Wing Wing Sec2 Upper To Trailing"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec2_trailing_to_lower {
      owner wing; label "Wing Wing Sec2 Trailing To Lower"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec2_lower_to_leading {
      owner wing; label "Wing Wing Sec2 Lower To Leading"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec3_leading_to_upper {
      owner wing; label "Wing Wing Sec3 Leading To Upper"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec3_upper_to_trailing {
      owner wing; label "Wing Wing Sec3 Upper To Trailing"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec3_trailing_to_lower {
      owner wing; label "Wing Wing Sec3 Trailing To Lower"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec3_lower_to_leading {
      owner wing; label "Wing Wing Sec3 Lower To Leading"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_1_leading_rail {
      owner wing; label "Wing Wing Seg 1 Leading Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_1_trailing_rail {
      owner wing; label "Wing Wing Seg 1 Trailing Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_1_upper_rail {
      owner wing; label "Wing Wing Seg 1 Upper Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_1_lower_rail {
      owner wing; label "Wing Wing Seg 1 Lower Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_2_leading_rail {
      owner wing; label "Wing Wing Seg 2 Leading Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_2_trailing_rail {
      owner wing; label "Wing Wing Seg 2 Trailing Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_2_upper_rail {
      owner wing; label "Wing Wing Seg 2 Upper Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_seg_2_lower_rail {
      owner wing; label "Wing Wing Seg 2 Lower Rail"; origin Derived; state Resolved; frame modelWorld;
    }
    object Line wing_sec1_chord {
      owner wing; label "Wing_Sec1 chord line"; origin Derived; state Resolved; frame wing_sec1_frame;
    }
    object Line wing_sec2_chord {
      owner wing; label "Wing_Sec2 chord line"; origin Derived; state Resolved; frame wing_sec2_frame;
    }
    object Line wing_sec3_chord {
      owner wing; label "Wing_Sec3 chord line"; origin Derived; state Resolved; frame wing_sec3_frame;
    }
    relationships {
    }
  }
  geometryMethods {
    geometryObjects.wing_sec1_leading_to_upper = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_leading_point;
      endPoint = geometryObjects.wing_sec1_upper_point;
    };
    geometryObjects.wing_sec1_upper_to_trailing = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_upper_point;
      endPoint = geometryObjects.wing_sec1_trailing_point;
    };
    geometryObjects.wing_sec1_trailing_to_lower = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_trailing_point;
      endPoint = geometryObjects.wing_sec1_lower_point;
    };
    geometryObjects.wing_sec1_lower_to_leading = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_lower_point;
      endPoint = geometryObjects.wing_sec1_leading_point;
    };
    geometryObjects.wing_sec2_leading_to_upper = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_leading_point;
      endPoint = geometryObjects.wing_sec2_upper_point;
    };
    geometryObjects.wing_sec2_upper_to_trailing = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_upper_point;
      endPoint = geometryObjects.wing_sec2_trailing_point;
    };
    geometryObjects.wing_sec2_trailing_to_lower = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_trailing_point;
      endPoint = geometryObjects.wing_sec2_lower_point;
    };
    geometryObjects.wing_sec2_lower_to_leading = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_lower_point;
      endPoint = geometryObjects.wing_sec2_leading_point;
    };
    geometryObjects.wing_sec3_leading_to_upper = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec3_leading_point;
      endPoint = geometryObjects.wing_sec3_upper_point;
    };
    geometryObjects.wing_sec3_upper_to_trailing = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec3_upper_point;
      endPoint = geometryObjects.wing_sec3_trailing_point;
    };
    geometryObjects.wing_sec3_trailing_to_lower = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec3_trailing_point;
      endPoint = geometryObjects.wing_sec3_lower_point;
    };
    geometryObjects.wing_sec3_lower_to_leading = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec3_lower_point;
      endPoint = geometryObjects.wing_sec3_leading_point;
    };
    geometryObjects.wing_seg_1_leading_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_leading_point;
      endPoint = geometryObjects.wing_sec2_leading_point;
    };
    geometryObjects.wing_seg_1_trailing_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_trailing_point;
      endPoint = geometryObjects.wing_sec2_trailing_point;
    };
    geometryObjects.wing_seg_1_upper_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_upper_point;
      endPoint = geometryObjects.wing_sec2_upper_point;
    };
    geometryObjects.wing_seg_1_lower_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_lower_point;
      endPoint = geometryObjects.wing_sec2_lower_point;
    };
    geometryObjects.wing_seg_2_leading_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_leading_point;
      endPoint = geometryObjects.wing_sec3_leading_point;
    };
    geometryObjects.wing_seg_2_trailing_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_trailing_point;
      endPoint = geometryObjects.wing_sec3_trailing_point;
    };
    geometryObjects.wing_seg_2_upper_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_upper_point;
      endPoint = geometryObjects.wing_sec3_upper_point;
    };
    geometryObjects.wing_seg_2_lower_rail = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_lower_point;
      endPoint = geometryObjects.wing_sec3_lower_point;
    };
    geometryObjects.wing_sec1_chord = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec1_leading_point;
      endPoint = geometryObjects.wing_sec1_trailing_point;
    };
    geometryObjects.wing_sec2_chord = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec2_leading_point;
      endPoint = geometryObjects.wing_sec2_trailing_point;
    };
    geometryObjects.wing_sec3_chord = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.wing_sec3_leading_point;
      endPoint = geometryObjects.wing_sec3_trailing_point;
    };
    geometryObjects.wing_sec1_leading_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x;
      y = configuration.translation_y;
      z = configuration.translation_z;
    };
    geometryObjects.wing_sec1_upper_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + 0.3 * configuration.wing_sec1_chord_length;
      y = configuration.translation_y;
      z = configuration.translation_z + 0.06 * configuration.wing_sec1_chord_length;
    };
    geometryObjects.wing_sec1_trailing_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.wing_sec1_chord_length;
      y = configuration.translation_y;
      z = configuration.translation_z;
    };
    geometryObjects.wing_sec1_lower_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + 0.3 * configuration.wing_sec1_chord_length;
      y = configuration.translation_y;
      z = configuration.translation_z + -0.06 * configuration.wing_sec1_chord_length;
    };
    geometryObjects.wing_sec2_leading_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep);
      y = configuration.translation_y + configuration.positioning_1_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral);
    };
    geometryObjects.wing_sec2_upper_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep) + 0.3 * configuration.wing_sec2_chord_length;
      y = configuration.translation_y + configuration.positioning_1_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral) + 0.06 * configuration.wing_sec2_chord_length;
    };
    geometryObjects.wing_sec2_trailing_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep) + configuration.wing_sec2_chord_length;
      y = configuration.translation_y + configuration.positioning_1_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral);
    };
    geometryObjects.wing_sec2_lower_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep) + 0.3 * configuration.wing_sec2_chord_length;
      y = configuration.translation_y + configuration.positioning_1_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral) + -0.06 * configuration.wing_sec2_chord_length;
    };
    geometryObjects.wing_sec3_leading_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep) + configuration.positioning_2_length * tan(configuration.positioning_2_sweep);
      y = configuration.translation_y + configuration.positioning_1_length + configuration.positioning_2_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral) + configuration.positioning_2_length * tan(configuration.positioning_2_dihedral);
    };
    geometryObjects.wing_sec3_upper_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep) + configuration.positioning_2_length * tan(configuration.positioning_2_sweep) + 0.3 * configuration.wing_sec3_chord_length;
      y = configuration.translation_y + configuration.positioning_1_length + configuration.positioning_2_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral) + configuration.positioning_2_length * tan(configuration.positioning_2_dihedral) + 0.06 * configuration.wing_sec3_chord_length;
    };
    geometryObjects.wing_sec3_trailing_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep) + configuration.positioning_2_length * tan(configuration.positioning_2_sweep) + configuration.wing_sec3_chord_length;
      y = configuration.translation_y + configuration.positioning_1_length + configuration.positioning_2_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral) + configuration.positioning_2_length * tan(configuration.positioning_2_dihedral);
    };
    geometryObjects.wing_sec3_lower_point = module Geometry.Points.PointXYZ {
      x = configuration.translation_x + configuration.positioning_1_length * tan(configuration.positioning_1_sweep) + configuration.positioning_2_length * tan(configuration.positioning_2_sweep) + 0.3 * configuration.wing_sec3_chord_length;
      y = configuration.translation_y + configuration.positioning_1_length + configuration.positioning_2_length;
      z = configuration.translation_z + configuration.positioning_1_length * tan(configuration.positioning_1_dihedral) + configuration.positioning_2_length * tan(configuration.positioning_2_dihedral) + -0.06 * configuration.wing_sec3_chord_length;
    };
  }
  annotation {
    identities {
      object "wing_sec1_leading_point" id "wing_wing_sec1_leading_point";
      object "wing_sec1_upper_point" id "wing_wing_sec1_upper_point";
      object "wing_sec1_trailing_point" id "wing_wing_sec1_trailing_point";
      object "wing_sec1_lower_point" id "wing_wing_sec1_lower_point";
      object "wing_sec2_leading_point" id "wing_wing_sec2_leading_point";
      object "wing_sec2_upper_point" id "wing_wing_sec2_upper_point";
      object "wing_sec2_trailing_point" id "wing_wing_sec2_trailing_point";
      object "wing_sec2_lower_point" id "wing_wing_sec2_lower_point";
      object "wing_sec3_leading_point" id "wing_wing_sec3_leading_point";
      object "wing_sec3_upper_point" id "wing_wing_sec3_upper_point";
      object "wing_sec3_trailing_point" id "wing_wing_sec3_trailing_point";
      object "wing_sec3_lower_point" id "wing_wing_sec3_lower_point";
      object "wing_sec1_leading_to_upper" id "wing_wing_sec1_leading_to_upper";
      object "wing_sec1_upper_to_trailing" id "wing_wing_sec1_upper_to_trailing";
      object "wing_sec1_trailing_to_lower" id "wing_wing_sec1_trailing_to_lower";
      object "wing_sec1_lower_to_leading" id "wing_wing_sec1_lower_to_leading";
      object "wing_sec2_leading_to_upper" id "wing_wing_sec2_leading_to_upper";
      object "wing_sec2_upper_to_trailing" id "wing_wing_sec2_upper_to_trailing";
      object "wing_sec2_trailing_to_lower" id "wing_wing_sec2_trailing_to_lower";
      object "wing_sec2_lower_to_leading" id "wing_wing_sec2_lower_to_leading";
      object "wing_sec3_leading_to_upper" id "wing_wing_sec3_leading_to_upper";
      object "wing_sec3_upper_to_trailing" id "wing_wing_sec3_upper_to_trailing";
      object "wing_sec3_trailing_to_lower" id "wing_wing_sec3_trailing_to_lower";
      object "wing_sec3_lower_to_leading" id "wing_wing_sec3_lower_to_leading";
      object "wing_seg_1_leading_rail" id "wing_wing_seg_1_leading_rail";
      object "wing_seg_1_trailing_rail" id "wing_wing_seg_1_trailing_rail";
      object "wing_seg_1_upper_rail" id "wing_wing_seg_1_upper_rail";
      object "wing_seg_1_lower_rail" id "wing_wing_seg_1_lower_rail";
      object "wing_seg_2_leading_rail" id "wing_wing_seg_2_leading_rail";
      object "wing_seg_2_trailing_rail" id "wing_wing_seg_2_trailing_rail";
      object "wing_seg_2_upper_rail" id "wing_wing_seg_2_upper_rail";
      object "wing_seg_2_lower_rail" id "wing_wing_seg_2_lower_rail";
      object "wing_sec1_chord" id "wing_wing_sec1_chord";
      object "wing_sec2_chord" id "wing_wing_sec2_chord";
      object "wing_sec3_chord" id "wing_wing_sec3_chord";
      parameter "translation_x" id "wing_translation_x";
      parameter "translation_y" id "wing_translation_y";
      parameter "translation_z" id "wing_translation_z";
      parameter "positioning_1_length" id "wing_positioning_1_length";
      parameter "positioning_1_sweep" id "wing_positioning_1_sweep";
      parameter "positioning_1_dihedral" id "wing_positioning_1_dihedral";
      parameter "positioning_2_length" id "wing_positioning_2_length";
      parameter "positioning_2_sweep" id "wing_positioning_2_sweep";
      parameter "positioning_2_dihedral" id "wing_positioning_2_dihedral";
      parameter "wing_sec1_chord_length" id "wing_wing_sec1_chord_length";
      parameter "wing_sec2_chord_length" id "wing_wing_sec2_chord_length";
      parameter "wing_sec3_chord_length" id "wing_wing_sec3_chord_length";
      frame "frame" id "wing_frame";
      frame "wing_sec1_frame" id "wing_wing_sec1_frame";
      frame "wing_sec2_frame" id "wing_wing_sec2_frame";
      frame "wing_sec3_frame" id "wing_wing_sec3_frame";
      method "wing_sec1_leading_to_upper" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec1_leading_to_upper";
      method "wing_sec1_upper_to_trailing" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec1_upper_to_trailing";
      method "wing_sec1_trailing_to_lower" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec1_trailing_to_lower";
      method "wing_sec1_lower_to_leading" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec1_lower_to_leading";
      method "wing_sec2_leading_to_upper" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec2_leading_to_upper";
      method "wing_sec2_upper_to_trailing" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec2_upper_to_trailing";
      method "wing_sec2_trailing_to_lower" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec2_trailing_to_lower";
      method "wing_sec2_lower_to_leading" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec2_lower_to_leading";
      method "wing_sec3_leading_to_upper" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec3_leading_to_upper";
      method "wing_sec3_upper_to_trailing" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec3_upper_to_trailing";
      method "wing_sec3_trailing_to_lower" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec3_trailing_to_lower";
      method "wing_sec3_lower_to_leading" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec3_lower_to_leading";
      method "wing_seg_1_leading_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_1_leading_rail";
      method "wing_seg_1_trailing_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_1_trailing_rail";
      method "wing_seg_1_upper_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_1_upper_rail";
      method "wing_seg_1_lower_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_1_lower_rail";
      method "wing_seg_2_leading_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_2_leading_rail";
      method "wing_seg_2_trailing_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_2_trailing_rail";
      method "wing_seg_2_upper_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_2_upper_rail";
      method "wing_seg_2_lower_rail" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_seg_2_lower_rail";
      method "wing_sec1_chord" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec1_chord";
      method "wing_sec2_chord" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec2_chord";
      method "wing_sec3_chord" catalog "method_twopointline_linebetweenpoints" id "make_wing_wing_sec3_chord";
      method "wing_sec1_leading_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec1_leading_point";
      method "wing_sec1_upper_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec1_upper_point";
      method "wing_sec1_trailing_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec1_trailing_point";
      method "wing_sec1_lower_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec1_lower_point";
      method "wing_sec2_leading_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec2_leading_point";
      method "wing_sec2_upper_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec2_upper_point";
      method "wing_sec2_trailing_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec2_trailing_point";
      method "wing_sec2_lower_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec2_lower_point";
      method "wing_sec3_leading_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec3_leading_point";
      method "wing_sec3_upper_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec3_upper_point";
      method "wing_sec3_trailing_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec3_trailing_point";
      method "wing_sec3_lower_point" catalog "method_pointxyz_pointxyz" id "make_wing_wing_sec3_lower_point";
    }
    diagram {
      place make_wing_wing_sec1_chord x 650.0 y 528.0;
      place make_wing_wing_sec1_leading_point x -650.0 y 80.0;
      place make_wing_wing_sec1_leading_to_upper x 650.0 y 80.0;
      place make_wing_wing_sec1_lower_point x -650.0 y 770.0;
      place make_wing_wing_sec1_lower_to_leading x 650.0 y 416.0;
      place make_wing_wing_sec1_trailing_point x -650.0 y 540.0;
      place make_wing_wing_sec1_trailing_to_lower x 650.0 y 304.0;
      place make_wing_wing_sec1_upper_point x -650.0 y 310.0;
      place make_wing_wing_sec1_upper_to_trailing x 650.0 y 192.0;
      place make_wing_wing_sec2_chord x 650.0 y 1088.0;
      place make_wing_wing_sec2_leading_point x -650.0 y 1000.0;
      place make_wing_wing_sec2_leading_to_upper x 650.0 y 640.0;
      place make_wing_wing_sec2_lower_point x -650.0 y 1690.0;
      place make_wing_wing_sec2_lower_to_leading x 650.0 y 976.0;
      place make_wing_wing_sec2_trailing_point x -650.0 y 1460.0;
      place make_wing_wing_sec2_trailing_to_lower x 650.0 y 864.0;
      place make_wing_wing_sec2_upper_point x -650.0 y 1230.0;
      place make_wing_wing_sec2_upper_to_trailing x 650.0 y 752.0;
      place make_wing_wing_sec3_chord x 650.0 y 1648.0;
      place make_wing_wing_sec3_leading_point x -650.0 y 1920.0;
      place make_wing_wing_sec3_leading_to_upper x 650.0 y 1200.0;
      place make_wing_wing_sec3_lower_point x -650.0 y 2610.0;
      place make_wing_wing_sec3_lower_to_leading x 650.0 y 1536.0;
      place make_wing_wing_sec3_trailing_point x -650.0 y 2380.0;
      place make_wing_wing_sec3_trailing_to_lower x 650.0 y 1424.0;
      place make_wing_wing_sec3_upper_point x -650.0 y 2150.0;
      place make_wing_wing_sec3_upper_to_trailing x 650.0 y 1312.0;
      place make_wing_wing_seg_1_leading_rail x 650.0 y 1760.0;
      place make_wing_wing_seg_1_lower_rail x 650.0 y 2096.0;
      place make_wing_wing_seg_1_trailing_rail x 650.0 y 1984.0;
      place make_wing_wing_seg_1_upper_rail x 650.0 y 1872.0;
      place make_wing_wing_seg_2_leading_rail x 650.0 y 2208.0;
      place make_wing_wing_seg_2_lower_rail x 650.0 y 2544.0;
      place make_wing_wing_seg_2_trailing_rail x 650.0 y 2432.0;
      place make_wing_wing_seg_2_upper_rail x 650.0 y 2320.0;
      place wing_positioning_1_dihedral x -360.0 y 640.0;
      place wing_positioning_1_length x -360.0 y 416.0;
      place wing_positioning_1_sweep x -360.0 y 528.0;
      place wing_positioning_2_dihedral x -360.0 y 976.0;
      place wing_positioning_2_length x -360.0 y 752.0;
      place wing_positioning_2_sweep x -360.0 y 864.0;
      place wing_translation_x x -1084.6390432520661 y 37.964247985377845;
      place wing_translation_y x -1611.32554931112 y 717.6737838293428;
      place wing_translation_z x -1379.04853368781 y 715.4408454764532;
      place wing_wing_sec1_chord x 980.0 y 528.0;
      place wing_wing_sec1_chord_length x -1000.0 y 1250.0;
      place wing_wing_sec1_leading_point x 60.0 y 80.0;
      place wing_wing_sec1_leading_to_upper x 980.0 y 80.0;
      place wing_wing_sec1_lower_point x 60.0 y 338.0;
      place wing_wing_sec1_lower_to_leading x 980.0 y 416.0;
      place wing_wing_sec1_trailing_point x 60.0 y 252.0;
      place wing_wing_sec1_trailing_to_lower x 980.0 y 304.0;
      place wing_wing_sec1_upper_point x 60.0 y 166.0;
      place wing_wing_sec1_upper_to_trailing x 980.0 y 192.0;
      place wing_wing_sec2_chord x 980.0 y 1088.0;
      place wing_wing_sec2_chord_length x -1000.0 y 1380.0;
      place wing_wing_sec2_leading_point x 250.0 y 80.0;
      place wing_wing_sec2_leading_to_upper x 980.0 y 640.0;
      place wing_wing_sec2_lower_point x 250.0 y 338.0;
      place wing_wing_sec2_lower_to_leading x 980.0 y 976.0;
      place wing_wing_sec2_trailing_point x 250.0 y 252.0;
      place wing_wing_sec2_trailing_to_lower x 980.0 y 864.0;
      place wing_wing_sec2_upper_point x 250.0 y 166.0;
      place wing_wing_sec2_upper_to_trailing x 980.0 y 752.0;
      place wing_wing_sec3_chord x 980.0 y 1648.0;
      place wing_wing_sec3_chord_length x -1000.0 y 1510.0;
      place wing_wing_sec3_leading_point x 440.0 y 80.0;
      place wing_wing_sec3_leading_to_upper x 980.0 y 1200.0;
      place wing_wing_sec3_lower_point x 440.0 y 338.0;
      place wing_wing_sec3_lower_to_leading x 980.0 y 1536.0;
      place wing_wing_sec3_trailing_point x 440.0 y 252.0;
      place wing_wing_sec3_trailing_to_lower x 980.0 y 1424.0;
      place wing_wing_sec3_upper_point x 440.0 y 166.0;
      place wing_wing_sec3_upper_to_trailing x 980.0 y 1312.0;
      place wing_wing_seg_1_leading_rail x 980.0 y 1760.0;
      place wing_wing_seg_1_lower_rail x 980.0 y 2096.0;
      place wing_wing_seg_1_trailing_rail x 980.0 y 1984.0;
      place wing_wing_seg_1_upper_rail x 980.0 y 1872.0;
      place wing_wing_seg_2_leading_rail x 980.0 y 2208.0;
      place wing_wing_seg_2_lower_rail x 980.0 y 2544.0;
      place wing_wing_seg_2_trailing_rail x 980.0 y 2432.0;
      place wing_wing_seg_2_upper_rail x 980.0 y 2320.0;
    }
  }
}
