MT OutlineProjection {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The outline of a solid seen square onto a plane (Open CASCADE hidden-line removal: the visible sharp edges and silhouettes, hidden ones too when hidden is true), lying in the plane. entities are the same edges as Sketch statements (fixed points, lines, arcs, circles and splines named ref.*) to paste into a sketch; ReferenceSketch keeps them linked."; useWhen "Use it to get the visible silhouette and sharp edges of a solid on a plane, for the exact cut line use SectionCurve."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output Integer loops;
    output List<String> entities;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Boolean hidden default false;
  }
  algorithm {
    operation outlineProjection;
  }
}
