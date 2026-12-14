MT HarnessSegment {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "One segment of a wiring harness written out as nodes, segments and wires (the KBL model). nodes are points and nodeNames their names (connectors, clips, branch points); segments are written FROM>TO (ECU>CLIP1); wires are written label|FROM|TO|cable type, optionally |colour (CAN_H|ECU|SENS|signal 4x0.25), each routed over the segments between its two nodes. index picks the segment (from 0): a round bundle between its two nodes of the packed diameter of the wires it carries (one wire its own diameter, two side by side, more packed loosely; covering adds 1 mm), carrying the whole harness as its record, so the wire list, harness bill and nailboard read it. A node where the bundle turns, with a segment shorter than the bend needs, is reported by the route check. Connectors are written NODE|housing|pins|part number (ECU|AMP 8-pin|8|1-967616-1), one at a node; a wire may then end on a pin: label|FROM|TO|cable|colour|from pin|to pin|signal (CAN_H|ECU|S|signal 4x0.25||3|1|CAN high). A pin carries one wire; the wire list, harness bill, KBL and VEC read them. Use Harness to get every segment in one module."; useWhen "Use it to model a single wiring segment as a solid, when you need to define nodes and segments individually."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter List<Point> nodes required;
    parameter List<String> nodeNames required;
    parameter List<String> segments required;
    parameter List<String> wires default [];
    parameter Integer index domain [0,512] default 0;
    parameter Length slack domain [0 m,10 m] default 0 m;
    parameter String covering default "none";
    parameter List<String> boardAngles default [];
    parameter List<String> connectors default [];
    parameter String name default "harness";
  }
  algorithm {
    operation harnessSegment;
  }
}
