import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { Circle, Download, Play, Plug, Radio, Square as StopIcon, Upload } from 'lucide-react';
import { api } from './model.js';
import GraphicsProblem, { startsAgain } from './graphicsStart.jsx';
import SaveStudyButton from './SaveStudyButton.jsx';
import { ARM_NAMES, JOINT_NAMES, column, jointFrames, origin, toDegrees } from './urKinematics.js';

// The digital twin of a Universal Robots arm: the arm in 3D, moving as the real controller (or the simulation) reports its joints.
// The arm is drawn here from the DH lengths, so it follows at the stream's rate without rebuilding the MT model.
const GREY = 0xd9dde2, BLUE = 0x1f6fb5;
const POLL_MS = 100, TRAIL = 240, HISTORY = 600;

function placeBetween(mesh, from, to) {
  const a = new THREE.Vector3(...from), b = new THREE.Vector3(...to), direction = b.clone().sub(a), length = direction.length();
  mesh.visible = length > 1e-6;
  if (!mesh.visible) return;
  mesh.position.copy(a.clone().add(b).multiplyScalar(0.5));
  mesh.scale.set(1, length, 1);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize());
}

function buildArm(scene) {
  const group = new THREE.Group();
  const make = (radius, color) => { const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, 1, 28), new THREE.MeshStandardMaterial({ color, metalness: 0.2, roughness: 0.45 })); group.add(mesh); return mesh; };
  const parts = {
    base: make(0.0925, GREY),
    links: [0.0925, 0.065, 0.055, 0.045, 0.045, 0.04].map(radius => make(radius, GREY)),
    joints: [0.0925, 0.0925, 0.0775, 0.055, 0.0475, 0.0475].map((radius, index) => make(radius, BLUE)),
  };
  const flange = make(0.0315, 0x9aa1a8);
  const axes = new THREE.AxesHelper(0.18);
  group.add(axes);
  const trailGeometry = new THREE.BufferGeometry();
  trailGeometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(TRAIL * 3), 3));
  trailGeometry.setDrawRange(0, 0);
  const trail = new THREE.Line(trailGeometry, new THREE.LineBasicMaterial({ color: 0xf5a524 }));
  trail.frustumCulled = false;
  scene.add(group, trail);
  return { group, parts, flange, axes, trail, trailCount: 0 };
}

function poseArm(arm, spec, q) {
  const frames = jointFrames(spec, q), points = frames.map(origin);
  placeBetween(arm.parts.base, points[0], [points[0][0], points[0][1], points[0][2] + 0.12]);
  const half = [0.1, 0.1, 0.075, 0.065, 0.06, 0.05];
  // link i runs from the frame before it to the frame after it, except the first, which is the column from the base to the shoulder
  placeBetween(arm.parts.links[0], [0, 0, 0.12], [points[1][0], points[1][1], points[1][2] + 0.0925]);
  for (let i = 1; i < 6; i += 1) placeBetween(arm.parts.links[i], points[i], points[i + 1]);
  placeBetween(arm.parts.joints[0], [0, 0, spec.d1 - 0.0925], [0, 0, spec.d1 + 0.0925]);   // joint 1: the shoulder block on the vertical axis
  for (let i = 1; i < 6; i += 1) {   // joint i + 1 turns about the z axis of frame i; its housing is centred on that axis
    const axis = column(frames[i], 2), centre = points[i];
    placeBetween(arm.parts.joints[i], centre.map((v, k) => v - axis[k] * half[i]), centre.map((v, k) => v + axis[k] * half[i]));
  }
  const last = frames[6], tip = points[6], out = column(last, 2);
  placeBetween(arm.flange, tip, tip.map((v, k) => v + out[k] * 0.006));
  arm.axes.matrixAutoUpdate = false;
  arm.axes.matrix.set(...last.flat());
  const positions = arm.trail.geometry.attributes.position;
  if (arm.trailCount < TRAIL) arm.trailCount += 1; else positions.array.copyWithin(0, 3);
  positions.array.set(tip, (arm.trailCount - 1) * 3);
  positions.needsUpdate = true;
  arm.trail.geometry.setDrawRange(0, arm.trailCount);
}

// The arm of the open MT model: its six DH lengths, read from the model's parameters (d1, a2, a3, d4, d5, d6), in metres.
const UNIT = { m: 1, mm: 0.001, cm: 0.01, in: 0.0254, ft: 0.3048 };
const metres = text => { const match = /^\s*(-?\d*\.?\d+(?:e[+-]?\d+)?)\s*(m|mm|cm|in|ft)?\s*$/i.exec(text || ''); return match ? Number(match[1]) * UNIT[(match[2] || 'm').toLowerCase()] : null; };
function modelArm(parameters) {
  const arm = {};
  for (const key of ['d1', 'a2', 'a3', 'd4', 'd5', 'd6']) {
    const value = metres((parameters || []).find(row => row.name === key)?.default);
    if (value === null) return null;
    arm[key] = value;
  }
  return arm;
}
const hasJoints = parameters => [1, 2, 3, 4, 5, 6].every(i => (parameters || []).some(row => row.name === `q${i}`));

const format = (value, digits = 1) => Number.isFinite(value) ? value.toFixed(digits) : '–';

export default startsAgain(TwinView);
function TwinView({ tools = null, modelName = '', sourcePath = '', onRetry }) {
  const [noGraphics, setNoGraphics] = useState('');
  const mount = useRef(null), scene = useRef({}), latest = useRef(null);
  const [state, setState] = useState(null), [offline, setOffline] = useState(''), [host, setHost] = useState(() => { try { return localStorage.getItem('mt-twin-host') || ''; } catch { return ''; } });
  const [recording, setRecording] = useState(false), [samples, setSamples] = useState(0);
  const recorded = useRef([]), history = useRef([]), chart = useRef(null);
  const arm = useMemo(() => modelArm(tools?.parameters), [tools?.parameters]), armKey = JSON.stringify(arm);
  const canSend = Boolean(tools?.run) && hasJoints(tools?.parameters);
  const [choice, setChoice] = useState(null), [note, setNote] = useState('');
  const effective = choice === 'model' && !arm ? null : choice ?? (arm ? 'model' : null);   // the open model's own arm when it has one

  useEffect(() => {   // the 3D scene
    const element = mount.current;
    let renderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch (failure) { setNoGraphics(failure.message || 'WebGL is unavailable.'); return undefined; }      // it took the whole page down
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    element.appendChild(renderer.domElement);
    const stage = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, 1, 0.05, 50);
    camera.up.set(0, 0, 1);
    camera.position.set(2.2, -2.6, 1.7);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(-0.45, 0, 0.55);
    controls.update();
    stage.add(new THREE.HemisphereLight(0xffffff, 0x3a4048, 1.1));
    const sun = new THREE.DirectionalLight(0xffffff, 1.6);
    sun.position.set(2, -3, 4);
    stage.add(sun);
    const grid = new THREE.GridHelper(4, 16, 0x6b7380, 0x3a4048);
    grid.rotation.x = Math.PI / 2;
    stage.add(grid);
    // Drawn on demand: when the camera moves (damping included), the arm is posed, or the view resizes.
    let dirty = true;
    const redraw = () => { dirty = true; };
    controls.addEventListener('change', redraw);
    scene.current = { stage, arm: buildArm(stage), model: null, redraw };
    const resize = () => { const { clientWidth: w, clientHeight: h } = element; if (!w || !h) return; renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); dirty = true; };
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    resize();
    let frame;
    const loop = () => { frame = requestAnimationFrame(loop); controls.update(); if (dirty) { dirty = false; renderer.render(stage, camera); } };
    loop();
    return () => { cancelAnimationFrame(frame); observer.disconnect(); controls.removeEventListener('change', redraw); controls.dispose(); renderer.dispose(); element.removeChild(renderer.domElement); };
  }, []);

  useEffect(() => {   // the twin takes its lengths from the open model, and follows an edit of d1 .. d6
    if (effective === 'model' && arm) api('/api/twin/configure', { method: 'POST', body: JSON.stringify({ model: modelName || 'MT model', arm }) }).then(setState).catch(() => {});
  }, [effective, armKey, modelName]);

  useEffect(() => {   // follow the stream: one request at a time, the next POLL_MS after the last one answered, none while the window is hidden
    let stopped = false, timer = 0, previous = '';
    const tick = async () => {
      if (document.hidden) { timer = setTimeout(tick, 500); return; }
      try {
        const next = await api('/api/twin/state');
        if (stopped) return;
        setOffline('');
        latest.current = next;
        const text = JSON.stringify(next);
        if (text !== previous) {   // an idle controller reports the same state again: nothing to redraw or re-render
          previous = text;
          setState(next);
          if (next.q && scene.current.arm) {
          poseArm(scene.current.arm, next.arm, next.q);
          scene.current.redraw?.();
          history.current.push(next.q);
          if (history.current.length > HISTORY) history.current.shift();
          drawChart();
          if (recorded.current.recording) { recorded.current.rows.push([next.time, ...next.q]); setSamples(recorded.current.rows.length); }
          }
        }
      } catch (failure) { if (!stopped) setOffline(failure.message); }
      if (!stopped) timer = setTimeout(tick, POLL_MS);
    };
    tick();
    return () => { stopped = true; clearTimeout(timer); };
  }, []);

  const drawChart = () => {
    const canvas = chart.current;
    if (!canvas) return;
    const context = canvas.getContext('2d'), { width, height } = canvas, rows = history.current;
    context.clearRect(0, 0, width, height);
    const colours = ['#e5484d', '#f5a524', '#46a758', '#12a594', '#3e63dd', '#ab4aba'];
    for (let joint = 0; joint < 6; joint += 1) {
      context.beginPath();
      context.strokeStyle = colours[joint];
      context.lineWidth = 1.5;
      rows.forEach((row, index) => { const x = rows.length > 1 ? index / (HISTORY - 1) * width : 0, y = height / 2 - (row[joint] / (2 * Math.PI)) * height * 0.95; if (index) context.lineTo(x, y); else context.moveTo(x, y); });
      context.stroke();
    }
  };

  const configure = async change => {
    try {
      const next = await api('/api/twin/configure', { method: 'POST', body: JSON.stringify(change) });
      setState(next);
      history.current = [];
      if (scene.current.arm) scene.current.arm.trailCount = 0;
    } catch (failure) { setOffline(failure.message); }
  };
  const sendPose = async () => {   // the arm's pose right now becomes the model's joint angles q1 .. q6
    const q = latest.current?.q;
    if (!q || !canSend) return;
    const values = Object.fromEntries(q.map((angle, index) => [`q${index + 1}`, `${Number(toDegrees(angle).toFixed(2))} deg`]));
    try { await tools.run('parameter.set', { values }); setNote('The pose is now in the model as q1 to q6 (an unsaved change: Save keeps it).'); } catch (failure) { setNote(failure.message); }
  };
  const connect = () => { try { localStorage.setItem('mt-twin-host', host); } catch { /* private window */ } configure({ source: 'rtde', host }); };
  const toggleRecording = () => {
    if (!recording) recorded.current = { recording: true, rows: [] };
    else recorded.current.recording = false;
    setSamples(recorded.current.rows?.length || 0);
    setRecording(!recording);
  };
  const download = () => {
    const rows = recorded.current.rows || [];
    const text = ['time_s,q1_rad,q2_rad,q3_rad,q4_rad,q5_rad,q6_rad', ...rows.map(row => row.join(','))].join('\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
    link.download = `${state?.model || 'robot'}-twin-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')}.csv`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  const live = state?.source === 'rtde';
  const status = offline ? { tone: 'bad', text: `Studio not answering: ${offline}` }
    : !state ? { tone: 'idle', text: 'Waiting for the first sample…' }
    : state.error ? { tone: 'bad', text: state.error }
    : live && !state.connected ? { tone: 'idle', text: `Connecting to ${state.host}…` }
    : { tone: 'good', text: live ? `Live from ${state.host}` : 'Simulation: a made-up motion, no robot needed' };
  const q = state?.q;

  return <div className="twin">
    <div className="twin-bar">
      <label>Robot <select value={effective || state?.model || 'UR10e'} onChange={event => { setChoice(event.target.value); if (event.target.value !== 'model') configure({ model: event.target.value }); }}>{arm && <option value="model">This model{modelName ? ` (${modelName})` : ''}</option>}{ARM_NAMES.map(name => <option key={name}>{name}</option>)}</select></label>
      <div className="twin-source" role="group" aria-label="Data source">
        <button type="button" className={!live ? 'active' : ''} onClick={() => configure({ source: 'sim' })}><Play size={14} /> Simulation</button>
        <button type="button" className={live ? 'active' : ''} onClick={connect}><Radio size={14} /> Robot (RTDE)</button>
      </div>
      <input value={host} onChange={event => setHost(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') connect(); }} placeholder="Controller address, e.g. 192.168.0.10" aria-label="Controller address" spellCheck="false" />
      <button type="button" className="twin-connect" onClick={connect} disabled={!host.trim()}><Plug size={14} /> Connect</button>
      <span className={`twin-status ${status.tone}`}><Circle size={9} fill="currentColor" /> {status.text}</span>
    </div>
    <div className="twin-body">
      <div className="twin-canvas" ref={mount} aria-label="Digital twin 3D view">{noGraphics && <GraphicsProblem reason={noGraphics} onRetry={onRetry} />}</div>
      <aside className="twin-panel">
        <section>
          <h3>Joints</h3>
          {JOINT_NAMES.map((name, index) => <div className="twin-joint" key={name}>
            <span>{name}</span><meter min={-360} max={360} value={q ? toDegrees(q[index]) : 0} /><b>{q ? format(toDegrees(q[index])) : '–'}°</b>
          </div>)}
        </section>
        <section>
          <h3>Tool point</h3>
          <div className="twin-grid">{['x', 'y', 'z'].map((axis, index) => <div key={axis}><span>{axis.toUpperCase()}</span><b>{state?.tcp ? format(state.tcp[index] * 1000, 0) : '–'} mm</b></div>)}</div>
        </section>
        <section>
          <h3>Robot state</h3>
          <dl>
            <dt>Robot mode</dt><dd>{state?.robot_mode ?? '–'}</dd>
            <dt>Safety</dt><dd className={state?.safety_mode && state.safety_mode !== 'normal' ? 'warn' : ''}>{state?.safety_mode ?? '–'}</dd>
            <dt>Program</dt><dd>{state?.runtime_state ?? '–'}</dd>
            <dt>Reach · payload</dt><dd>{state ? `${state.arm.reach} m · ${state.arm.payload} kg` : '–'}</dd>
          </dl>
        </section>
        <section>
          <h3>Joint history</h3>
          <canvas ref={chart} width="560" height="120" className="twin-chart" aria-label="Joint angles over the last seconds" />
        </section>
        <section className="twin-record">
          <button type="button" onClick={toggleRecording} className={recording ? 'recording' : ''}>{recording ? <><StopIcon size={14} /> Stop recording</> : <><Circle size={14} /> Record</>}</button>
          <button type="button" onClick={download} disabled={!samples}><Download size={14} /> Save CSV</button>
          <SaveStudyButton workspace="twin" path={sourcePath} project={sourcePath.startsWith('User Library/') ? undefined : 'Robotics'} />
          <button type="button" onClick={sendPose} disabled={!canSend || !q} title={canSend ? 'Write the current joint angles into the model as q1 to q6' : 'The open model has no q1 to q6 parameters'}><Upload size={14} /> Send pose to model</button>
          <small>{note || (samples ? `${samples} samples` : 'Records the joint angles as the twin moves.')}</small>
        </section>
        <p className="twin-note">Read-only: it never moves the robot.</p>
      </aside>
    </div>
  </div>;
}
