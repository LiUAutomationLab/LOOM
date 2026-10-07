MT Wing {
  descriptor { version "0.4"; usage Instance; designId "threesectionwing"; componentId "wing"; savedRevision 37; }
  naturalLanguage { summary "Three placed cross-sections with a shared sampled profile and a derived straight-line skeleton."; }
  configuration {
    parameter Length offset_x default 2.8 m;
    parameter Length offset_z default 0.5 m;
    parameter Length inner_distance default 0.5 m;
    parameter Length outer_distance default 3.0 m;
    parameter Angle inner_sweep default 2.0 deg;
    parameter Angle outer_sweep default 5.0 deg;
    parameter Angle inner_elevation default 0.0 deg;
    parameter Angle outer_elevation default 0.0 deg;
    parameter Real tip_scale default 0.5 ;
  }
  engineering {
    product product { label "Aircraft model"; }
    function describe_fuselage { label "Unspecified function of Fuselage."; }
    function describe_wing { label "Unspecified function of Wing."; }
    component fuselage { label "Fuselage"; parent product; quantity 1; role "Source-described component."; functions [describe_fuselage]; }
    component wing { label "Wing"; parent fuselage; quantity 1; role "Source-described component."; functions [describe_wing]; sourceId "Wing"; geometry geometryObjects; }
  }
  geometryObjects {
    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame fuselage_frame {
      parent world;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame wing_frame {
      parent fuselage_frame;
      translation [configuration.offset_x, 0.0, configuration.offset_z];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame root_section_frame {
      parent wing_frame;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame middle_section_frame {
      parent wing_frame;
      translation [configuration.inner_distance * sin(configuration.inner_sweep), configuration.inner_distance * cos(configuration.inner_sweep) * cos(configuration.inner_elevation), configuration.inner_distance * cos(configuration.inner_sweep) * sin(configuration.inner_elevation)];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame tip_section_frame {
      parent wing_frame;
      translation [configuration.inner_distance * sin(configuration.inner_sweep) + configuration.outer_distance * sin(configuration.outer_sweep), configuration.inner_distance * cos(configuration.inner_sweep) * cos(configuration.inner_elevation) + configuration.outer_distance * cos(configuration.outer_sweep) * cos(configuration.outer_elevation), configuration.inner_distance * cos(configuration.inner_sweep) * sin(configuration.inner_elevation) + configuration.outer_distance * cos(configuration.outer_sweep) * sin(configuration.outer_elevation)];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame root_profile_frame {
      parent root_section_frame;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame middle_profile_frame {
      parent middle_section_frame;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    frame CoordinateFrame tip_profile_frame {
      parent tip_section_frame;
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [configuration.tip_scale, configuration.tip_scale, configuration.tip_scale];
    }
    frame CoordinateFrame section_profile_profile_local {
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    object CrossSection root_section {
      owner wing; label "Root Section"; origin Provided; state Resolved; frame root_section_frame;
      profileFrame root_profile_frame;
      sourceId "Wing_Sec1";
    }
    object CrossSection middle_section {
      owner wing; label "Middle Section"; origin Provided; state Resolved; frame middle_section_frame;
      profileFrame middle_profile_frame;
      sourceId "Wing_Sec2";
    }
    object CrossSection tip_section {
      owner wing; label "Tip Section"; origin Provided; state Resolved; frame tip_section_frame;
      profileFrame tip_profile_frame;
      sourceId "Wing_Sec3";
    }
    object Point root_leading {
      owner wing; label "Root Leading"; origin Derived; state Resolved; frame world;
    }
    object Point root_trailing {
      owner wing; label "Root Trailing"; origin Derived; state Resolved; frame world;
    }
    object Point middle_leading {
      owner wing; label "Middle Leading"; origin Derived; state Resolved; frame world;
    }
    object Point middle_trailing {
      owner wing; label "Middle Trailing"; origin Derived; state Resolved; frame world;
    }
    object Point tip_leading {
      owner wing; label "Tip Leading"; origin Derived; state Resolved; frame world;
    }
    object Point tip_trailing {
      owner wing; label "Tip Trailing"; origin Derived; state Resolved; frame world;
    }
    object Line root_chord {
      owner wing; label "Root Chord"; origin Derived; state Resolved; frame world;
    }
    object Line middle_chord {
      owner wing; label "Middle Chord"; origin Derived; state Resolved; frame world;
    }
    object Line tip_chord {
      owner wing; label "Tip Chord"; origin Derived; state Resolved; frame world;
    }
    object Line inner_leading {
      owner wing; label "Inner Leading"; origin Derived; state Resolved; frame world;
    }
    object Line outer_leading {
      owner wing; label "Outer Leading"; origin Derived; state Resolved; frame world;
    }
    object Line inner_trailing {
      owner wing; label "Inner Trailing"; origin Derived; state Resolved; frame world;
    }
    object Line outer_trailing {
      owner wing; label "Outer Trailing"; origin Derived; state Resolved; frame world;
    }
    object GeometricAssembly wing_skeleton {
      owner wing; label "Wing Skeleton"; origin Derived; state Resolved; frame wing_frame;
      members [root_chord, middle_chord, tip_chord, inner_leading, outer_leading, inner_trailing, outer_trailing];
    }
    object GeometricAssembly wing_assembly {
      owner wing; label "Wing Assembly"; origin Provided; state Resolved; frame wing_frame;
      members [root_section, middle_section, tip_section, wing_skeleton];
    }
    object Profile section_profile_airfoil {
      owner wing; label "Section Profile / Airfoil"; origin Provided; state Resolved; frame section_profile_profile_local;
      sourceId "NACA0012";
    }
    relationships {
      relation ReferenceFor relation28 { reference root_section; target middle_section; }
      relation ReferenceFor relation29 { reference middle_section; target tip_section; }
      relation MirrorSymmetry mirror0 { target wing_assembly; frame world; planeOrigin [0, 0, 0]; planeNormal [0, 1, 0]; }
    }
  }
  geometryMethods {
    geometryObjects.root_section.profile = geometryObjects.section_profile_airfoil;
    geometryObjects.middle_section.profile = geometryObjects.section_profile_airfoil;
    geometryObjects.tip_section.profile = geometryObjects.section_profile_airfoil;
    geometryObjects.section_profile_airfoil.samples = [[1, 0, -0.00126], [0.9875, 0, -0.0030004180415], [0.975, 0, -0.00471438572941], [0.9625, 0, -0.00640256842113], [0.95, 0, -0.00806559133343], [0.9375, 0, -0.00970403933653], [0.925, 0, -0.0113184567357], [0.9125, 0, -0.0129093470398], [0.9, 0, -0.0144771727147], [0.8875, 0, -0.0160223549226], [0.875, 0, -0.0175452732434], [0.8625, 0, -0.0190462653789], [0.85, 0, -0.0205256268372], [0.8375, 0, -0.0219836105968], [0.825, 0, -0.0234204267471], [0.8125, 0, -0.024836242105], [0.8, 0, -0.0262311798047], [0.7875, 0, -0.0276053188583], [0.775, 0, -0.0289586936852], [0.7625, 0, -0.0302912936071], [0.75, 0, -0.0316030623052], [0.7375, 0, -0.0328938972373], [0.725, 0, -0.0341636490097], [0.7125, 0, -0.0354121207001], [0.7, 0, -0.0366390671268], [0.6875, 0, -0.0378441940595], [0.675, 0, -0.0390271573644], [0.6625, 0, -0.0401875620783], [0.65, 0, -0.0413249614032], [0.6375, 0, -0.042438855614], [0.625, 0, -0.043528690869], [0.6125, 0, -0.0445938579126], [0.6, 0, -0.0456336906587], [0.5875, 0, -0.04664746464], [0.575, 0, -0.0476343953088], [0.5625, 0, -0.0485936361694], [0.55, 0, -0.0495242767241], [0.5375, 0, -0.0504253402064], [0.525, 0, -0.0512957810767], [0.5125, 0, -0.0521344822472], [0.5, 0, -0.0529402520006], [0.4875, 0, -0.0537118205596], [0.475, 0, -0.0544478362583], [0.4625, 0, -0.0551468612564], [0.45, 0, -0.0558073667285], [0.4375, 0, -0.0564277274483], [0.425, 0, -0.0570062156697], [0.4125, 0, -0.0575409941929], [0.4, 0, -0.0580301084765], [0.3875, 0, -0.0584714776309], [0.375, 0, -0.0588628840933], [0.3625, 0, -0.059201961739], [0.35, 0, -0.0594861821311], [0.3375, 0, -0.0597128385384], [0.325, 0, -0.059879027262], [0.3125, 0, -0.0599816256958], [0.3, 0, -0.060017266394], [0.2875, 0, -0.059982306219], [0.275, 0, -0.05987278938], [0.2625, 0, -0.0596844028137], [0.25, 0, -0.059412421875], [0.2375, 0, -0.059051643633], [0.225, 0, -0.0585963041308], [0.2125, 0, -0.0580399746271], [0.2, 0, -0.0573754299024], [0.1875, 0, -0.0565944788455], [0.175, 0, -0.0556877432118], [0.1625, 0, -0.054644363746], [0.15, 0, -0.0534516022043], [0.1375, 0, -0.0520942903127], [0.125, 0, -0.0505540468987], [0.1125, 0, -0.0488081315259], [0.1, 0, -0.0468277042382], [0.0875, 0, -0.0445750655553], [0.075, 0, -0.0419990347204], [0.0625, 0, -0.0390266537476], [0.05, 0, -0.0355468568262], [0.0375, 0, -0.0313738751622], [0.025, 0, -0.0261471986426], [0.0125, 0, -0.0189390266528], [0, 0, 0], [0.0125, 0, 0.0189390266528], [0.025, 0, 0.0261471986426], [0.0375, 0, 0.0313738751622], [0.05, 0, 0.0355468568262], [0.0625, 0, 0.0390266537476], [0.075, 0, 0.0419990347204], [0.0875, 0, 0.0445750655553], [0.1, 0, 0.0468277042382], [0.1125, 0, 0.0488081315259], [0.125, 0, 0.0505540468987], [0.1375, 0, 0.0520942903127], [0.15, 0, 0.0534516022043], [0.1625, 0, 0.054644363746], [0.175, 0, 0.0556877432118], [0.1875, 0, 0.0565944788455], [0.2, 0, 0.0573754299024], [0.2125, 0, 0.0580399746271], [0.225, 0, 0.0585963041308], [0.2375, 0, 0.059051643633], [0.25, 0, 0.059412421875], [0.2625, 0, 0.0596844028137], [0.275, 0, 0.05987278938], [0.2875, 0, 0.059982306219], [0.3, 0, 0.060017266394], [0.3125, 0, 0.0599816256958], [0.325, 0, 0.059879027262], [0.3375, 0, 0.0597128385384], [0.35, 0, 0.0594861821311], [0.3625, 0, 0.059201961739], [0.375, 0, 0.0588628840933], [0.3875, 0, 0.0584714776309], [0.4, 0, 0.0580301084765], [0.4125, 0, 0.0575409941929], [0.425, 0, 0.0570062156697], [0.4375, 0, 0.0564277274483], [0.45, 0, 0.0558073667285], [0.4625, 0, 0.0551468612564], [0.475, 0, 0.0544478362583], [0.4875, 0, 0.0537118205596], [0.5, 0, 0.0529402520006], [0.5125, 0, 0.0521344822472], [0.525, 0, 0.0512957810767], [0.5375, 0, 0.0504253402064], [0.55, 0, 0.0495242767241], [0.5625, 0, 0.0485936361694], [0.575, 0, 0.0476343953088], [0.5875, 0, 0.04664746464], [0.6, 0, 0.0456336906587], [0.6125, 0, 0.0445938579126], [0.625, 0, 0.043528690869], [0.6375, 0, 0.042438855614], [0.65, 0, 0.0413249614032], [0.6625, 0, 0.0401875620783], [0.675, 0, 0.0390271573644], [0.6875, 0, 0.0378441940595], [0.7, 0, 0.0366390671268], [0.7125, 0, 0.0354121207001], [0.725, 0, 0.0341636490097], [0.7375, 0, 0.0328938972373], [0.75, 0, 0.0316030623052], [0.7625, 0, 0.0302912936071], [0.775, 0, 0.0289586936852], [0.7875, 0, 0.0276053188583], [0.8, 0, 0.0262311798047], [0.8125, 0, 0.024836242105], [0.825, 0, 0.0234204267471], [0.8375, 0, 0.0219836105968], [0.85, 0, 0.0205256268372], [0.8625, 0, 0.0190462653789], [0.875, 0, 0.0175452732434], [0.8875, 0, 0.0160223549226], [0.9, 0, 0.0144771727147], [0.9125, 0, 0.0129093470398], [0.925, 0, 0.0113184567357], [0.9375, 0, 0.00970403933653], [0.95, 0, 0.00806559133343], [0.9625, 0, 0.00640256842113], [0.975, 0, 0.00471438572941], [0.9875, 0, 0.0030004180415], [1, 0, 0.00126]];
    geometryObjects.section_profile_airfoil.representation = "OrderedSamples";
    geometryObjects.section_profile_airfoil.plane = "XZ";
    geometryObjects.section_profile_airfoil.closure = "Open";
    geometryObjects.root_leading = module Geometry.Points.PointXYZ {
      x = configuration.offset_x;
      y = 0.0;
      z = configuration.offset_z;
    };
    geometryObjects.root_trailing = module Geometry.Points.PointXYZ {
      x = configuration.offset_x + 1.0;
      y = 0.0;
      z = configuration.offset_z;
    };
    geometryObjects.middle_leading = module Geometry.Points.PointXYZ {
      x = configuration.offset_x + configuration.inner_distance * sin(configuration.inner_sweep);
      y = configuration.inner_distance * cos(configuration.inner_sweep) * cos(configuration.inner_elevation);
      z = configuration.offset_z + configuration.inner_distance * cos(configuration.inner_sweep) * sin(configuration.inner_elevation);
    };
    geometryObjects.middle_trailing = module Geometry.Points.PointXYZ {
      x = configuration.offset_x + (configuration.inner_distance * sin(configuration.inner_sweep) + 1.0);
      y = configuration.inner_distance * cos(configuration.inner_sweep) * cos(configuration.inner_elevation);
      z = configuration.offset_z + configuration.inner_distance * cos(configuration.inner_sweep) * sin(configuration.inner_elevation);
    };
    geometryObjects.tip_leading = module Geometry.Points.PointXYZ {
      x = configuration.offset_x + (configuration.inner_distance * sin(configuration.inner_sweep) + configuration.outer_distance * sin(configuration.outer_sweep) + configuration.tip_scale * 0.0);
      y = configuration.inner_distance * cos(configuration.inner_sweep) * cos(configuration.inner_elevation) + configuration.outer_distance * cos(configuration.outer_sweep) * cos(configuration.outer_elevation) + configuration.tip_scale * 0.0;
      z = configuration.offset_z + (configuration.inner_distance * cos(configuration.inner_sweep) * sin(configuration.inner_elevation) + configuration.outer_distance * cos(configuration.outer_sweep) * sin(configuration.outer_elevation) + configuration.tip_scale * 0.0);
    };
    geometryObjects.tip_trailing = module Geometry.Points.PointXYZ {
      x = configuration.offset_x + (configuration.inner_distance * sin(configuration.inner_sweep) + configuration.outer_distance * sin(configuration.outer_sweep) + configuration.tip_scale * 1.0);
      y = configuration.inner_distance * cos(configuration.inner_sweep) * cos(configuration.inner_elevation) + configuration.outer_distance * cos(configuration.outer_sweep) * cos(configuration.outer_elevation) + configuration.tip_scale * 0.0;
      z = configuration.offset_z + (configuration.inner_distance * cos(configuration.inner_sweep) * sin(configuration.inner_elevation) + configuration.outer_distance * cos(configuration.outer_sweep) * sin(configuration.outer_elevation) + configuration.tip_scale * 0.0);
    };
    geometryObjects.root_chord = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.root_leading;
      endPoint = geometryObjects.root_trailing;
    };
    geometryObjects.middle_chord = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.middle_leading;
      endPoint = geometryObjects.middle_trailing;
    };
    geometryObjects.tip_chord = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.tip_leading;
      endPoint = geometryObjects.tip_trailing;
    };
    geometryObjects.inner_leading = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.root_leading;
      endPoint = geometryObjects.middle_leading;
    };
    geometryObjects.outer_leading = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.middle_leading;
      endPoint = geometryObjects.tip_leading;
    };
    geometryObjects.inner_trailing = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.root_trailing;
      endPoint = geometryObjects.middle_trailing;
    };
    geometryObjects.outer_trailing = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.middle_trailing;
      endPoint = geometryObjects.tip_trailing;
    };
  }
  annotation {
    identities {
      object "root_section" id "wing_root_section";
      object "middle_section" id "wing_middle_section";
      object "tip_section" id "wing_tip_section";
      object "root_leading" id "wing_root_leading";
      object "root_trailing" id "wing_root_trailing";
      object "middle_leading" id "wing_middle_leading";
      object "middle_trailing" id "wing_middle_trailing";
      object "tip_leading" id "wing_tip_leading";
      object "tip_trailing" id "wing_tip_trailing";
      object "root_chord" id "wing_root_chord";
      object "middle_chord" id "wing_middle_chord";
      object "tip_chord" id "wing_tip_chord";
      object "inner_leading" id "wing_inner_leading";
      object "outer_leading" id "wing_outer_leading";
      object "inner_trailing" id "wing_inner_trailing";
      object "outer_trailing" id "wing_outer_trailing";
      object "wing_skeleton" id "wing_wing_skeleton";
      object "wing_assembly" id "wing_wing_assembly";
      object "section_profile_airfoil" id "wing_section_profile_airfoil";
      parameter "offset_x" id "wing_offset_x";
      parameter "offset_z" id "wing_offset_z";
      parameter "inner_distance" id "wing_inner_distance";
      parameter "outer_distance" id "wing_outer_distance";
      parameter "inner_sweep" id "wing_inner_sweep";
      parameter "outer_sweep" id "wing_outer_sweep";
      parameter "inner_elevation" id "wing_inner_elevation";
      parameter "outer_elevation" id "wing_outer_elevation";
      parameter "tip_scale" id "wing_tip_scale";
      frame "world" id "wing_world";
      frame "fuselage_frame" id "wing_fuselage_frame";
      frame "wing_frame" id "wing_wing_frame";
      frame "root_section_frame" id "wing_root_section_frame";
      frame "middle_section_frame" id "wing_middle_section_frame";
      frame "tip_section_frame" id "wing_tip_section_frame";
      frame "root_profile_frame" id "wing_root_profile_frame";
      frame "middle_profile_frame" id "wing_middle_profile_frame";
      frame "tip_profile_frame" id "wing_tip_profile_frame";
      frame "section_profile_profile_local" id "wing_section_profile_profile_local";
      method "root_leading" catalog "method_pointxyz_pointxyz" id "root_leading_method";
      method "root_trailing" catalog "method_pointxyz_pointxyz" id "root_trailing_method";
      method "middle_leading" catalog "method_pointxyz_pointxyz" id "middle_leading_method";
      method "middle_trailing" catalog "method_pointxyz_pointxyz" id "middle_trailing_method";
      method "tip_leading" catalog "method_pointxyz_pointxyz" id "tip_leading_method";
      method "tip_trailing" catalog "method_pointxyz_pointxyz" id "tip_trailing_method";
      method "root_chord" catalog "method_twopointline_linebetweenpoints" id "root_chord_method";
      method "middle_chord" catalog "method_twopointline_linebetweenpoints" id "middle_chord_method";
      method "tip_chord" catalog "method_twopointline_linebetweenpoints" id "tip_chord_method";
      method "inner_leading" catalog "method_twopointline_linebetweenpoints" id "inner_leading_method";
      method "outer_leading" catalog "method_twopointline_linebetweenpoints" id "outer_leading_method";
      method "inner_trailing" catalog "method_twopointline_linebetweenpoints" id "inner_trailing_method";
      method "outer_trailing" catalog "method_twopointline_linebetweenpoints" id "outer_trailing_method";
    }
    diagram {
      place inner_leading_method x 170.0 y 620.0;
      place inner_trailing_method x 170.0 y 980.0;
      place middle_chord_method x 170.0 y 260.0;
      place middle_leading_method x -650.0 y 540.0;
      place middle_trailing_method x -650.0 y 770.0;
      place outer_leading_method x 170.0 y 800.0;
      place outer_trailing_method x 170.0 y 1160.0;
      place root_chord_method x 170.0 y 80.0;
      place root_leading_method x -958.1572135436037 y -209.56151962286899;
      place root_trailing_method x -727.039303385901 y 217.02153039632645;
      place tip_chord_method x 170.0 y 440.0;
      place tip_leading_method x -650.0 y 1000.0;
      place tip_trailing_method x -650.0 y 1230.0;
      place wing_inner_distance x -1896.0910778564833 y 471.42669141895084;
      place wing_inner_elevation x -2316.3340192043893 y 887.7366255144033;
      place wing_inner_leading x 510.0 y 620.0;
      place wing_inner_sweep x -2218.1001371742113 y 764.1083676268861;
      place wing_inner_trailing x 510.0 y 980.0;
      place wing_middle_chord x 510.0 y 260.0;
      place wing_middle_leading x -250.0 y 540.0;
      place wing_middle_section x 130.0 y 1560.0;
      place wing_middle_trailing x -250.0 y 770.0;
      place wing_offset_x x -2154.7788621310337 y 140.2860301011633;
      place wing_offset_z x -1771.44765777442 y -118.01007912941164;
      place wing_outer_distance x -2051.14325113035 y 1243.5472644795882;
      place wing_outer_elevation x -1876.015089163237 y 1547.0438957475994;
      place wing_outer_leading x 510.0 y 800.0;
      place wing_outer_sweep x -1859.8353909465022 y 1756.255144032922;
      place wing_outer_trailing x 510.0 y 1160.0;
      place wing_root_chord x 510.0 y 80.0;
      place wing_root_leading x -250.0 y 80.0;
      place wing_root_section x -250.0 y 1560.0;
      place wing_root_trailing x -250.0 y 310.0;
      place wing_section_profile_airfoil x 510.0 y 1700.0;
      place wing_tip_chord x 510.0 y 440.0;
      place wing_tip_leading x -250.0 y 1000.0;
      place wing_tip_scale x -1157.1742112482852 y 1699.5799039780522;
      place wing_tip_section x 510.0 y 1560.0;
      place wing_tip_trailing x -250.0 y 1230.0;
      place wing_wing_assembly x 130.0 y 1700.0;
      place wing_wing_skeleton x -250.0 y 1700.0;
    }
  }
}
