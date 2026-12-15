MT CustomFrameMember {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Native weldment member index (from 0) of a frame whose section is a profile you drew: the closed profile section (a sketch, or a Closed polygon profile) is centred on its extent and swept along each line in paths, its width side across and its height side up (rotation turns it about the member's axis). Joints work as for the standard sections, using the section's bounding box as its size: corner miter, butt, butt2 or none (corners: one per joint, in path order), the weld gap, and tee square or cope. name is the stock name shown in the cut list (empty gives Custom width x height). stockLength and kerf are for the cut plan. The member carries its material and cut-list properties. anchor puts that point of the section on the line instead of its centre: its area centroid, or a corner or side middle of its box (centroid and the box points work best with mitred corners); mirror flips the section side for side (horizontal) or up for down (vertical). curves are members along curves too (arcs, splines, sketch paths; open), numbered after the lines: the section is carried along the curve without twisting and joins its neighbours at its ends by the curve's end tangents (a tee onto the side of a curved member is left as drawn); its Cut length is the developed centre-line length. Butt joints and tees size the cut by where the anchored section really lies, so an off-centre anchor butts flush. fitTo names bodies made by other features that the members must fit between, such as two rails for a cross bar: each end that reaches one of them is cut where it meets it, flat or coped to a round one."; useWhen "Use it when you need a weldment member with a custom drawn profile section, rather than a standard structural profile."; }
  outputs {
    output Solid solid;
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
    parameter Integer index domain [0,4096] default 0;
    parameter List<String> corners default [];
    parameter List<Solid> fitTo default [];
  }
  steps {
    operation customFrameMember;
  }
}
