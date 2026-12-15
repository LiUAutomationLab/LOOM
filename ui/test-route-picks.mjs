// Tool guide audit, batch D (2026-12-09): pipe and cable routing by clicks instead of typed Port/Route/Cursor references.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { routeInTrace, pickablesOf, portOnText, parsePortOn, portOnWords, portMarkers, portNamesOf, portClickValues, wantsPortMarkers, alongOf, alongValues, alongFieldFor,
  listParts, nearestOnPolyline, harnessNodes, namesWith, withSegment, withoutSegment, segmentsOf, nodeMarkers, leadFor, bindingsAfterLead, moduleOfReference } from './src/routePicks.js';
import { toolPromptFor } from './src/toolPrompts.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const WIRE = {
  meshes: [
    { id: 'm1', ports: [{ name: 'outlet', kind: 'pipe', position: [0.04, 0.02, 0.01], direction: [1, 0, 0], size: 0.025 }, { name: 'frame', kind: 'csys', position: [0, 0, 0], direction: [0, 0, 1] }] },
    { id: 'm2', ports: [{ name: 'inlet', kind: 'pipe', position: [0.3, 0.12, 0.01], direction: [-1, 0, 0] }] },
    { id: 'm3' },
  ],
  curves: [{ id: 'c1', points: [[0, 0, 0], [1, 0, 0]], provenance: { source_points: [{ coordinates: [0, 0, 0] }, { coordinates: [1, 0, 0] }, { coordinates: [1, 1, 0] }] } }],
};
const moduleOf = id => ({ m1: 'pump', m2: 'tankPort', c1: 'route' }[id] || null);

test('TG-017 TG-019 TG-028 TG-033: the ports on the parts are markers, and a click writes PortOn for the server to turn into Port in', () => {
  const { ports, curves } = pickablesOf(WIRE);
  assert.deepEqual(ports.map(port => `${port.objectId}:${port.name}`), ['m1:outlet', 'm2:inlet'], 'a coordinate system is no port to route to');
  assert.deepEqual(curves[0].corners, [[0, 0, 0], [1, 0, 0], [1, 1, 0]], 'a route is measured along its own corner points');
  const markers = portMarkers(ports, moduleOf, ['PortOn(pump.solid, "outlet")']);
  assert.deepEqual(markers.map(marker => [marker.label, marker.chosen]), [['pump: outlet', true], ['tankPort: inlet', false]]);
  assert.equal(portOnText('pump.solid', 'outlet'), 'PortOn(pump.solid, "outlet")');
  assert.deepEqual(parsePortOn('PortOn(pump.solid, "outlet")'), { solid: 'pump.solid', name: 'outlet' });
  assert.equal(portOnWords('PortOn(pump.solid, "outlet")'), 'pump: outlet');
  assert.deepEqual(portClickValues('Geometry.Pipes.PipeRoute', 'startPort', markers[0], 'pump.solid'), { startPort: 'PortOn(pump.solid, "outlet")' });
  assert.ok(wantsPortMarkers('Geometry.Cables.SplineCable', { name: 'endPort', type: 'Port' }));
  assert.ok(!wantsPortMarkers('Geometry.Pipes.PipeRun', { name: 'route', type: 'Curve' }));
});

test('TG-034: Port in names come from the chosen part, and a marker fills the part and the name at once', () => {
  const { ports } = pickablesOf(WIRE);
  assert.deepEqual(portNamesOf(ports, moduleOf, moduleOfReference('pump.solid')), ['outlet']);
  assert.deepEqual(portClickValues('Geometry.Pipes.PortIn', 'name', { name: 'outlet' }, 'pump.solid'), { solid: 'pump.solid', name: '"outlet"' });
  assert.ok(wantsPortMarkers('Geometry.Pipes.PortIn', { name: 'name', type: 'String' }));
  const form = read('./src/ModuleForm.jsx');
  assert.match(form, /<PortNameChoices ports=\{routePicks\.ports\}/);
  assert.match(toolPromptFor('Geometry.Pipes.PortIn', 'name'), /Choose one of the part/);
});

test('TG-137 TG-139 TG-142 TG-143: a click on the route sets the distance, the first station or the piece', () => {
  const corners = [[0, 0, 0], [1, 0, 0], [1, 1, 0]];
  assert.deepEqual(alongOf(corners, 1, 0.5), { along: 1.5, piece: 'straight', index: 1 });
  assert.deepEqual(alongOf(corners, 0, 0.95), { along: 0.95, piece: 'bend', index: 0 }, 'near an inner corner is its bend');
  assert.deepEqual(alongValues('Geometry.Pipes.RouteStation', { along: 0.25 }, m => `${m * 1000} mm`), { distance: '250 mm' });
  assert.deepEqual(alongValues('Geometry.Pipes.RouteStations', { along: 0.1 }, m => `${m * 1000} mm`), { start: '100 mm' });
  assert.deepEqual(alongValues('Geometry.Pipes.PipePiece', { piece: 'bend', index: 0 }), { piece: '"bend"', index: '0' });
  assert.equal(alongFieldFor('Geometry.Pipes.PipeBranch'), 'distance');
  const near = nearestOnPolyline([[0, 0], [100, 0], [100, 100]], 98, 40);
  assert.equal(near.segment, 1); assert.ok(Math.abs(near.t - 0.4) < 1e-9);
  assert.match(read('./src/commandMap.js'), /class: 'Geometry\.Pipes\.RouteStations', bindings: \{ pitch: '300 mm' \}/, 'Stations opens with a 300 mm pitch written');
});

test('TG-015 TG-018: the harness builder names the clicked nodes and joins two of them into a segment', () => {
  const nodes = harnessNodes('[Pick(0, 0, 0), Pick(100 mm, 0 mm, 0 mm), b.point]', '["ECU"]');
  assert.deepEqual(nodes.map(node => [node.name, node.at]), [['ECU', [0, 0, 0]], ['', [0.1, 0, 0]], ['', null]]);
  assert.equal(namesWith('["ECU"]', 3, 1, 'CLIP1'), '["ECU", "CLIP1", "N3"]');
  assert.equal(withSegment('["ECU>CLIP1"]', 'CLIP1', 'N3'), '["ECU>CLIP1", "CLIP1>N3"]');
  assert.equal(withSegment('["ECU>CLIP1"]', 'CLIP1', 'ECU'), '["ECU>CLIP1"]', 'a segment is not added twice');
  assert.deepEqual(segmentsOf(withoutSegment('["A>B", "B>C"]', 0)), ['B>C']);
  assert.deepEqual(nodeMarkers(nodes, 0).map(marker => [marker.key, marker.chosen]), [['node:0', true], ['node:1', false]], 'a node written as a reference has no spot');
  assert.deepEqual(listParts('["A|B|C", "x, y"]'), ['"A|B|C"', '"x, y"']);
  assert.match(read('./src/ModuleForm.jsx'), /<HarnessBuilder rowName=\{row\.name\}/);
});

test('TG-113 TG-138 TG-140 TG-014: a route row with no route leads to Pipe route, and the panel comes back with it', () => {
  const route = { name: 'route', type: 'Curve', required: true };
  assert.equal(leadFor('Geometry.Pipes.PipeRun', route, {}, [{ text: 'sketch1.curve', type: 'Curve' }]).opens, 'Geometry.Pipes.PipeRoute');
  assert.equal(leadFor('Geometry.Cables.CableRun', route, {}, []).label, 'Make a route first');
  assert.equal(leadFor('Geometry.Pipes.PipeRun', route, {}, [{ text: 'r.route', type: 'Route' }]), null, 'a model with a route needs no lead');
  assert.equal(leadFor('Geometry.Pipes.PipeRun', route, { route: 'r.curve' }, []), null);
  assert.equal(leadFor('Geometry.Pipes.PipeRoute', { name: 'startPort', type: 'Port', required: true }, {}, [], []).opens, 'Geometry.Pipes.PortAt');
  assert.equal(leadFor('Geometry.Pipes.PipeRoute', { name: 'startPort', type: 'Port', required: true }, {}, [], [{ name: 'outlet' }]), null);
  const pending = { values: { outsideDiameter: '25 mm', wall: '' }, row: route };
  assert.deepEqual(bindingsAfterLead(pending, { class: 'Geometry.Pipes.PipeRoute', name: 'route1' }), { outsideDiameter: '25 mm', route: 'route1.curve' });
  assert.deepEqual(bindingsAfterLead({ values: {}, row: { name: 'routeA', type: 'Route' } }, { class: 'Geometry.Pipes.PipeRoute', name: 'r2' }), { routeA: 'r2.route' });
  assert.deepEqual(bindingsAfterLead({ values: {}, row: { name: 'startPort', type: 'Port' } }, { class: 'Geometry.Pipes.PortAt', name: 'pa', bindings: { name: '"outlet"' } }), { startPort: 'PortOn(pa.solid, "outlet")' });
  const ribbon = read('./src/Ribbon.jsx');
  assert.match(ribbon, /window\.addEventListener\(LEAD_FOR_FEATURE, onLead\)/);
  assert.match(ribbon, /backFromLead\(\{ class: inserting\.class, name: result\?\.name \|\| name, bindings \}\)/);
  assert.match(read('./src/ModuleForm.jsx'), /<LeadButton className=\{module\.class\}/);
});

test('TG-029 TG-030 TG-032 TG-038: the cursor walk is in All modules only; Pipe route says where it went', () => {
  const map = read('./src/commandMap.js');
  for (const cls of ['CursorAt', 'CursorGo', 'CursorTurn', 'CursorRoute']) assert.doesNotMatch(map, new RegExp(`class: 'Geometry\\.Pipes\\.${cls}'`), cls);
  assert.match(map, /Walking a route step by step: Cursor, Go, Turn and Cursor route in All modules/);
  assert.match(toolPromptFor('Geometry.Pipes.CursorGo', 'cursor'), /For routing by clicks use Pipe route/);
});

test('batch D: the 3D view draws the markers, and every routed row says to click', () => {
  const view = read('./src/ThreeWireframe.jsx');
  assert.match(view, /attachPickOverlay\(\{ container, place: at => toPixels\(toThreePoint\(at\)\), wake \}\)/);
  assert.match(view, /window\.mtPickables = pickablesOf\(evaluated\?\.wireframe\)/);
  for (const [cls, row] of [['PipeRoute', 'startPort'], ['PipeRoute', 'endPort'], ['PipeClose', 'startPort'], ['SplineCable', 'startPort'], ['CableTravel', 'routeA'], ['CableRun', 'route'],
    ['PipeRun', 'route'], ['PipeFittings', 'route'], ['PipePiece', 'index'], ['PipeBranch', 'distance'], ['RouteStation', 'distance'], ['RouteStations', 'start'], ['Harness', 'segments']])
    assert.match(toolPromptFor(`Geometry.X.${cls}`, row), /[Cc]lick/, `${cls}.${row}`);
  assert.match(toolPromptFor('Geometry.Pipes.PipeRoute', 'radius'), /Bend radius/, 'the rows not rewritten keep their hint');
});

test('a route that a pipe runs on is read from the trace, so it can still be clicked along', () => {
  const trace = [{ instance_path: 'make_output.cls', outputs: { route: { points: [{ coordinates: [0, 0, 0] }, { coordinates: [2, 0, 0] }] }, length: 2 } }, { instance_path: 'make_output.sub.way', outputs: { curve: { points: [[0, 0, 0], [1, 0, 0]] } } }];
  assert.deepEqual(routeInTrace(trace, 'cls.route'), [[0, 0, 0], [2, 0, 0]]);
  for (const none of ['cls.length', 'way.curve', 'cls', '', null]) assert.equal(routeInTrace(trace, none), null);
  assert.equal(routeInTrace(null, 'cls.route'), null);
});
