MT ds {
  naturalLanguage { summary "Reusable extracted geometry."; }
  descriptor { version "0.4"; usage Template; }
  methodSignature {
    input Point input_rib5_base_left cardinality [1, 1];
    input Point input_rib5_base_right cardinality [1, 1];
    input Point input_rib5_top_left cardinality [1, 1];
    input Point input_rib5_top_right cardinality [1, 1];
    input Point input_rib6_base_left cardinality [1, 1];
    input Point input_rib6_base_right cardinality [1, 1];
    input Point input_rib6_top_left cardinality [1, 1];
    input Point input_rib6_top_right cardinality [1, 1];
    output GeometryCollection classGeometry;
    expose Line rail5_base_left source geometry.rail5_baseLeft;
    expose Line rail5_base_right source geometry.rail5_baseRight;
    expose Line rail5_top_left source geometry.rail5_topLeft;
    expose Line rail5_top_right source geometry.rail5_topRight;
  }
  configuration {

  
  }
  geometry {

    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0.0, 0.0, 0.0, 1.0];
      scale [1.0, 1.0, 1.0];
    }
    object Line rail5_baseLeft {
       label "Rail5 Base Left"; origin Derived; state Resolved; frame world;
      method Geometry.Curves.TwoPointLine {
        startPoint = geometry.input_rib5_base_left;
        endPoint = geometry.input_rib6_base_left;
      };
    }
    object Line rail5_baseRight {
       label "Rail5 Base Right"; origin Derived; state Resolved; frame world;
      method Geometry.Curves.TwoPointLine {
        startPoint = geometry.input_rib5_base_right;
        endPoint = geometry.input_rib6_base_right;
      };
    }
    object Line rail5_topRight {
       label "Rail5 Top Right"; origin Derived; state Resolved; frame world;
      method Geometry.Curves.TwoPointLine {
        startPoint = geometry.input_rib5_top_right;
        endPoint = geometry.input_rib6_top_right;
      };
    }
    object Line rail5_topLeft {
       label "Rail5 Top Left"; origin Derived; state Resolved; frame world;
      method Geometry.Curves.TwoPointLine {
        startPoint = geometry.input_rib5_top_left;
        endPoint = geometry.input_rib6_top_left;
      };
    }
    object Point input_rib5_base_left { origin Provided; state Placeholder; }
    object Point input_rib5_base_right { origin Provided; state Placeholder; }
    object Point input_rib5_top_right { origin Provided; state Placeholder; }
    object Point input_rib5_top_left { origin Provided; state Placeholder; }
    object Point input_rib6_base_left { origin Provided; state Placeholder; }
    object Point input_rib6_base_right { origin Provided; state Placeholder; }
    object Point input_rib6_top_right { origin Provided; state Placeholder; }
    object Point input_rib6_top_left { origin Provided; state Placeholder; }
    relationships {
    }
    object GeometricAssembly classGeometry { origin Derived; state Resolved; members [rail5_baseLeft, rail5_baseRight, rail5_topLeft, rail5_topRight]; }

    output GeometryCollection classGeometry { realization auto; }
    operation compositePointLine;

  }
}
