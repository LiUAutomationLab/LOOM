// Row hints for the pipe and cable tools now that their rows take clicks (tool guide audit, batch D, 2026-12-09): a port is a marker on the part,
// a route is clicked in the 3D view, a station is a click on the route, a harness is built from clicked nodes (routePicks.js). Merged into
// toolPrompts.js after toolPromptsHints.js, so these replace the typed-reference wording there for the same rows.

const PORT_START = 'Click the port the run starts at: every port on the parts shows as a marker with its name while this row is open. No marker? Add a port first (Port on part).';
const PORT_END = 'Click the port the run ends at, the same way. The run arrives along the way a pipe leaves that port.';
const VIA = 'Optional: click the points the run passes on the way, in order. Each becomes a corner.';
const ROUTE = 'Click the route in the 3D view (the line Pipe route made) or choose it from the list. No route yet? Make a pipe route first.';
const ROUTE_AT = 'Click the route in the 3D view, or choose it from the list. Then click on the route where it goes: that sets the distance.';
const CURSOR = 'Choose the step before (a Cursor, Go or Turn step): the walk carries on from where it ended. For routing by clicks use Pipe route.';

export const PROMPTS = {
  PipeRoute: { startPort: PORT_START, endPort: PORT_END, via: VIA },
  PipeClose: { startPort: 'Click the port at one side of the gap (its marker on the part).', endPort: 'Click the port at the other side of the gap.' },
  SplineCable: { startPort: 'Click the connector the cable starts at: every port on the parts shows as a marker while this row is open. No marker? Add a port first.',
    endPort: 'Click the connector the cable ends at, the same way.' },
  CableTravel: { routeA: 'Click the route with the joint at its first pose (the line in the 3D view), or choose it from the list. Make it with Pipe route while the joint is posed that way, or let Cable travel from cable (Cables) copy one route at both poses for you.',
    routeB: 'Click the same route made with the joint at its second pose. The cable is cut to the longer of the two, plus the allowance.' },
  PortIn: { solid: 'Click a port marker on the part (it fills the part and the port name at once), or click the part as it is placed now.',
    name: 'Choose one of the part\'s ports below, or click its marker in the 3D view.' },
  CableRun: { route: 'Click the route the cable follows (a Pipe route line or a sketch line) in the 3D view. No route yet? Make a route first.' },
  PipeRun: { route: 'Click the route the pipe follows (a Pipe route line or a 3D sketch) in the 3D view. No route yet? Make a pipe route first.' },
  PipeFittings: { route: ROUTE },
  PipePiece: { route: ROUTE, index: 'Click the straight or the bend on the route in the 3D view, or type its number (from 0).', piece: 'straight for a cut length of pipe, bend for an elbow. A click on the route sets it.' },
  PipeBranch: { route: ROUTE_AT, distance: 'How far along the route the branch sits, e.g. 500 mm: click on the route to set it.' },
  PipeSpec: { route: ROUTE, lineClass: 'A ready class. What you type in the rows below wins over it.', size: 'The nominal size of the whole line, e.g. DN50.', line: 'The line tag, e.g. 50-CW-001.' },
  PipeSlope: { route: ROUTE, fall: 'Millimetres per metre: 10 is 1 percent.' },
  PipeLengths: { route: ROUTE, pieces: 'Choose the pieces of pipe, e.g. the pieces of a Fittings step.', longest: 'The length of pipe you buy, e.g. 6000 mm. 0 takes it from the Line class.' },
  FlangeJoint: { route: ROUTE_AT, distance: 'How far along the route the joint sits: click on the route to set it.' },
  PipeValve: { route: ROUTE_AT, distance: 'How far along the route the middle of the valve sits: click on the route to set it.' },
  PipeInline: { route: ROUTE_AT, distance: 'How far along the route the middle of the part sits: click on the route to set it.', part: 'Click the part. It needs a port at each end (Port on part).' },
  PipeSupports: { route: ROUTE, start: 'Where the first support stands along the route: click on the route to set it.', pitch: 'The distance between two. 0 takes the one suggested for steel pipe full of water.' },
  HoseAssembly: { route: ROUTE, size: 'The nominal size of the hose, DN6 to DN51.' },
  RouteStation: { route: ROUTE_AT, distance: 'How far along the route the point sits, e.g. 500 mm: click on the route to set it.' },
  RouteStations: { route: ROUTE, start: 'Where the first station is along the route, e.g. 100 mm: click on the route to set it.', pitch: 'The spacing between stations, e.g. 300 mm for pipe clips.' },
  Harness: { nodeNames: 'One name per node, in the same order: type them below, one box per node (blank ones become N1, N2 ...).',
    segments: 'Click two nodes, below or on their markers in the 3D view, to join them with a segment. The list reads FROM>TO.' },
  HarnessSegment: { nodeNames: 'One name per node, in the same order: type them below, one box per node.', segments: 'Click two nodes, below or in the 3D view, to join them with a segment.' },
  CursorAt: { port: 'Choose the port to start the walk from (a Port in or Port step). For routing by clicks use Pipe route.' },
  CursorGo: { cursor: CURSOR },
  CursorTurn: { cursor: CURSOR },
  CursorRoute: { cursor: 'Choose the last step of the walk (a Go or Turn step).', endPort: 'Choose the port the route ends on (a Port in or Port step).' },
};
export const LABELS = {
  PipePiece: { index: 'Piece number' },
  RouteStations: { start: 'First station' },
};
