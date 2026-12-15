MT CustomStructuralMember {
  descriptor { version "0.1"; usage Template; }
  about { summary "Weldment members with a section you drew: the closed profile section (a sketch, or a Closed polygon profile), centred on its extent, is swept along every line in paths, mitred, butted or coped where they meet like StructuralMember (corner, corners, gap, tee). Use it for non-standard sections, built-up profiles and cold-formed shapes. name is the stock name in the cut list (empty gives Custom width x height); stockLength and kerf are for the cut plan. Each member is its own solid listed by Weldments > Cut list and Cut plan. anchor puts that point of the section on the line instead of its centre: its area centroid, or a corner or side middle of its box (centroid and the box points work best with mitred corners); mirror flips the section side for side (horizontal) or up for down (vertical). curves are members along curves too (arcs, splines, sketch paths; open), numbered after the lines: the section is carried along the curve without twisting and joins its neighbours at its ends by the curve's end tangents (a tee onto the side of a curved member is left as drawn); its Cut length is the developed centre-line length. Butt joints and tees size the cut by where the anchored section really lies, so an off-centre anchor butts flush. Where three or more members meet at a corner, such as the corner of a box frame, each is cut to the ones it would run into, so no two share any material. fitTo names bodies made by other features that the members must fit between, such as two rails for a cross bar: each end that reaches one of them is cut where it meets it, flat or coped to a round one."; useWhen "Use it to sweep a custom closed profile along lines, choosing mitre, butt, or cope for corners."; }
  outputs {
    output List<Solid> members source steps.members;
  }
  parameters {
    parameter List<Line> paths required;
    parameter List<Curve> curves default [];
    parameter ClosedProfile section required;
    parameter String name default "";
    parameter Angle rotation domain [-180 deg,180 deg] default 0 deg;
    parameter String corner domain ["miter", "butt", "butt2", "none"] default "miter";
    parameter String tee domain ["square", "cope"] default "square";
    parameter Length gap domain [0 m,0.05 m] default 0 m;
    parameter Length stockLength domain [0.1 m,30 m] default 6 m;
    parameter Length kerf domain [0 m,0.02 m] default 0.003 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String anchor domain ["centre", "centroid", "top left", "top centre", "top right", "middle left", "middle right", "bottom left", "bottom centre", "bottom right"] default "centre";
    parameter String mirror domain ["none", "horizontal", "vertical"] default "none";
    parameter List<String> corners default [];
    parameter List<Solid> fitTo default [];
  }
  steps {
    let List<Solid> members = [];
    for each i in range(count(inputs.paths) + count(inputs.curves)) {
      module Geometry.Weldments.CustomFrameMember member;
      member.index = i;
      member.paths = inputs.paths;
      member.curves = inputs.curves;
      member.section = inputs.section;
      member.name = inputs.name;
      member.rotation = inputs.rotation;
      member.corner = inputs.corner;
      member.corners = inputs.corners; member.fitTo = inputs.fitTo;
      member.tee = inputs.tee;
      member.gap = inputs.gap;
      member.stockLength = inputs.stockLength;
      member.kerf = inputs.kerf;
      member.material = inputs.material; member.colour = inputs.colour;
      member.anchor = inputs.anchor;
      member.mirror = inputs.mirror;
      append member.solid to members;
    }
  }
}
