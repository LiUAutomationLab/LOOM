import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { Camera, Circle, Copy, Download, Globe, Scan, Video } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import NumberInput from './NumberInput.jsx';
import { CAMERAS, cameraInfo, decodeDepth, depthColour, detectPart, detection3DArray, intrinsics, placeLabels, plyFromDepth, projectionScale } from './cameraVision.js';
import { scenePoint, solidColor } from './sceneGeometry.js';
import { t } from './i18n/index.js';

// Camera vision: what a depth camera (an Intel RealSense, as on the WARA GoFa) sees of the open model.
// The virtual camera renders the model's solids as colour and as depth, measures the parts it can see (the ground truth a detector is scored against)
// and speaks the messages of a vision pipeline: sensor_msgs/CameraInfo and vision_msgs/Detection3DArray in the camera's optical frame.
// A real camera can be shown too: a webcam (a RealSense also shows up as one, for its colour stream) or an MJPEG stream address.
const RENDER_WIDTH = 640, SAMPLES = 260, SOURCES = [['virtual', 'Virtual camera', Camera], ['webcam', 'Webcam', Video], ['stream', 'Stream URL', Globe]];

function surfaceSamples(row, count) {   // points on the solid's surface, in scene coordinates, area-weighted and the same every time
  const v = row.vertices, tri = row.triangles, area = [];
  let total = 0;
  for (const [a, b, c] of tri) {
    const x = [v[b][0] - v[a][0], v[b][1] - v[a][1], v[b][2] - v[a][2]], y = [v[c][0] - v[a][0], v[c][1] - v[a][1], v[c][2] - v[a][2]];
    total += Math.hypot(x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]) / 2;
    area.push(total);
  }
  const out = new Float32Array(count * 3);
  let seed = 12345;
  const random = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
  for (let i = 0; i < count; i += 1) {
    const pick = random() * total;
    let lo = 0, hi = area.length - 1;
    while (lo < hi) { const mid = (lo + hi) >> 1; if (area[mid] < pick) lo = mid + 1; else hi = mid; }
    const [a, b, c] = tri[lo];
    let s = random(), u = random();
    if (s + u > 1) { s = 1 - s; u = 1 - u; }
    const p = [0, 1, 2].map(k => v[a][k] + s * (v[b][k] - v[a][k]) + u * (v[c][k] - v[a][k]));
    out.set(scenePoint(p), i * 3);
  }
  return out;
}

function buildScene(rows) {
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a9399, 1.1));
  const sun = new THREE.DirectionalLight(0xffffff, 1.8);
  sun.position.set(2, 5, 3);
  scene.add(sun);
  const parts = [], lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity], named = {};
  for (const row of rows) {
    if (!row.closed || !row.vertices?.length || !row.triangles?.length) continue;
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(row.vertices.flatMap(scenePoint), 3));
    geometry.setIndex(row.triangles.flat());
    geometry.computeVertexNormals();
    const clear = row.opacity !== undefined && row.opacity < 1;
    const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: solidColor(row), side: THREE.DoubleSide, roughness: clear ? 0.08 : 0.65, transparent: clear, opacity: clear ? row.opacity : 1, depthWrite: !clear }));
    mesh.renderOrder = clear ? 2 : 0;
    scene.add(mesh);
    const label = row.label || row.id;
    const rowLo = [0, 1, 2].map(k => Math.min(...row.vertices.map(p => p[k]))), rowHi = [0, 1, 2].map(k => Math.max(...row.vertices.map(p => p[k])));
    rowLo.forEach((value, k) => { lo[k] = Math.min(lo[k], value); hi[k] = Math.max(hi[k], rowHi[k]); });
    named[label] = { lo: rowLo, hi: rowHi };
    parts.push({ label, mesh, clear, samples: surfaceSamples(row, SAMPLES) });
  }
  return { scene, parts, lo, hi, named, empty: parts.length === 0 };
}

const DEPTH_MATERIAL = max => new THREE.ShaderMaterial({
  side: THREE.DoubleSide,
  uniforms: { uMax: { value: max } },
  vertexShader: 'varying float vDepth; void main() { vec4 v = modelViewMatrix * vec4(position, 1.0); vDepth = -v.z; gl_Position = projectionMatrix * v; }',
  fragmentShader: 'uniform float uMax; varying float vDepth; void main() { float d = floor(clamp(vDepth / uMax, 0.0, 1.0) * 65535.0 + 0.5); float hi = floor(d / 256.0); gl_FragColor = vec4(hi / 255.0, (d - hi * 256.0) / 255.0, 0.0, 1.0); }',
});

function aim(camera, position, target) {
  camera.position.set(...scenePoint(position));
  const goal = new THREE.Vector3(...scenePoint(target)), direction = goal.clone().sub(camera.position).normalize();
  const vertical = Math.abs(direction.y) > 0.98;   // looking straight up or down: "up" in the picture is the model's +X
  camera.up.set(vertical ? 1 : 0, vertical ? 0 : 1, 0);
  camera.lookAt(goal);
  camera.updateMatrixWorld(true);
}

function startingPose(data) {
  if (data.empty) return { p: [0, -1, 0.5], t: [0, 0, 0] };
  const camera = Object.entries(data.named).find(([name]) => /camera(body|$)/i.test(name))?.[1];
  if (camera) {   // the model has its own camera: look from its underside, straight down
    const x = (camera.lo[0] + camera.hi[0]) / 2, y = (camera.lo[1] + camera.hi[1]) / 2;
    return { p: [x, y, camera.lo[2] - 0.001], t: [x, y, camera.lo[2] - 1] };
  }
  const centre = data.lo.map((value, k) => (value + data.hi[k]) / 2), size = Math.max(...data.hi.map((value, k) => value - data.lo[k]));
  return { p: [centre[0], centre[1] - 1.0 * size, centre[2] + 0.45 * size], t: centre };
}

const round = (value, digits = 3) => Number(value.toFixed(digits));
const stamp = () => new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-');
function saveBlob(blob, name) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
const canvasBlob = canvas => new Promise((resolve, reject) => { try { canvas.toBlob(blob => (blob ? resolve(blob) : reject(new Error('the image cannot be read'))), 'image/png'); } catch (failure) { reject(failure); } });

export default function CameraView({ meshes, modelName }) {
  const data = useMemo(() => buildScene(meshes || []), [meshes]);
  const [source, setSource] = useState(() => { const asked = window.mtCameraRequest?.source; window.mtCameraRequest = null; return asked || 'virtual'; });
  useEffect(() => { const onCommand = event => { const asked = /^source:(virtual|webcam|stream)$/.exec(event.detail?.command || '')?.[1]; if (asked) { window.mtCameraRequest = null; setSource(asked); } }; window.addEventListener('mt-camera-command', onCommand); return () => window.removeEventListener('mt-camera-command', onCommand); }, []);
  const [modeKey, setModeKey] = useState('d435i_depth');
  const [pose, setPose] = useState(() => startingPose(data));
  const [noise, setNoise] = useState(false);
  const [filter, setFilter] = useState('');
  const [frameId, setFrameId] = useState('cam_wrist');
  const [streamUrl, setStreamUrl] = useState(() => { try { return localStorage.getItem('mt-camera-stream') || ''; } catch { return ''; } });
  const [devices, setDevices] = useState([]);
  const [deviceId, setDeviceId] = useState('');
  const [result, setResult] = useState({ detections: [], k: null, valid: 0 });
  const [note, setNote] = useState('');
  const [problem, setProblem] = useState('');
  const rgb = useRef(null), depthCanvas = useRef(null), overlay = useRef(null), video = useRef(null), image = useRef(null);
  const depthSpan = useRef(null), gl = useRef(null), depthImage = useRef(null), drag = useRef(null);
  const mode = CAMERAS[modeKey];
  const size = { width: RENDER_WIDTH, height: Math.round(RENDER_WIDTH * mode.height / mode.width) };

  useEffect(() => { setPose(startingPose(data)); }, [data]);
  useEffect(() => () => { const state = gl.current; if (state) { state.target?.dispose(); state.renderer.dispose(); gl.current = null; } }, []);

  // the virtual camera: colour and depth passes, then the parts it can see
  useEffect(() => {
    if (source !== 'virtual') return;
    let state = gl.current;
    try {
      if (!state) {
        const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
        state = gl.current = { renderer, camera: new THREE.PerspectiveCamera(60, 1, 0.02, 40), target: null, depthMaterial: null };
      }
      const { renderer, camera } = state;
      renderer.setSize(size.width, size.height, false);
      camera.fov = mode.vfov; camera.aspect = size.width / size.height; camera.far = 40; camera.updateProjectionMatrix();
      const [scaleX, scaleY] = projectionScale(intrinsics(mode, size.width, size.height));   // the picture is the one the published figures describe (audit ROB-007)
      camera.projectionMatrix.elements[0] = scaleX; camera.projectionMatrix.elements[5] = scaleY; camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
      aim(camera, pose.p, pose.t);
      data.scene.background = new THREE.Color(0xdfe6ea);
      renderer.setRenderTarget(null);
      renderer.setClearColor(0xdfe6ea, 1);
      renderer.render(data.scene, camera);
      for (const canvas of [rgb.current, overlay.current, depthCanvas.current]) if (canvas) { canvas.width = size.width; canvas.height = size.height; }
      rgb.current.getContext('2d').drawImage(renderer.domElement, 0, 0, size.width, size.height);
      // depth: every solid drawn with a shader that writes its distance along the optical axis into two colour channels
      if (!state.target || state.target.width !== size.width || state.target.height !== size.height) { state.target?.dispose(); state.target = new THREE.WebGLRenderTarget(size.width, size.height); }
      state.depthMaterial?.dispose();
      state.depthMaterial = DEPTH_MATERIAL(mode.maxRange);
      data.scene.background = null;
      data.scene.overrideMaterial = state.depthMaterial;
      data.parts.forEach(part => { part.mesh.visible = !part.clear; });
      renderer.setRenderTarget(state.target);
      renderer.setClearColor(0x000000, 0);
      renderer.clear();
      renderer.render(data.scene, camera);
      const bytes = new Uint8Array(size.width * size.height * 4);
      renderer.readRenderTargetPixels(state.target, 0, 0, size.width, size.height, bytes);
      renderer.setRenderTarget(null);
      data.scene.overrideMaterial = null;
      data.parts.forEach(part => { part.mesh.visible = true; });
      const depth = decodeDepth(bytes, size.width, size.height, mode.maxRange, { minRange: mode.minRange, noise });
      depthImage.current = { depth, mode, size };
      const context = depthCanvas.current.getContext('2d'), picture = context.createImageData(size.width, size.height);
      let valid = 0, near = Infinity, far = 0;
      for (let i = 0; i < depth.length; i += 1) if (depth[i] > 0) { valid += 1; near = Math.min(near, depth[i]); far = Math.max(far, depth[i]); }
      const span = far - near > 0.05 ? [near, far] : [Math.max(0, near - 0.1), near + 0.1];   // the colours spread over what is actually in view
      for (let i = 0; i < depth.length; i += 1) {
        const [r, g, b] = depthColour(depth[i], span[0], span[1]);
        picture.data.set([r, g, b, 255], i * 4);
      }
      depthSpan.current = valid ? span : null;
      context.putImageData(picture, 0, 0);
      // the parts in view, in the optical frame: x right, y down, z forward
      const k = intrinsics(mode, size.width, size.height), inverse = camera.matrixWorldInverse, wanted = filter.split(',').map(word => word.trim().toLowerCase()).filter(Boolean);
      const point = new THREE.Vector3(), found = [];
      for (const part of data.parts) {
        if (wanted.length && !wanted.some(word => part.label.toLowerCase().includes(word))) continue;
        const points = [];
        for (let i = 0; i < part.samples.length; i += 3) { point.set(part.samples[i], part.samples[i + 1], part.samples[i + 2]).applyMatrix4(inverse); points.push([point.x, -point.y, -point.z]); }
        const detection = detectPart(part.label, points, k, depth);
        if (detection) found.push(detection);
      }
      found.sort((a, b) => b.score - a.score);
      setResult({ detections: found, k, valid: valid / depth.length, span: depthSpan.current });
      setProblem('');
    } catch (failure) { setProblem(t('The virtual camera cannot render here: {why}', { why: failure.message })); }
  }, [source, data, pose, modeKey, noise, filter]);

  // the boxes of the detections over the colour image
  useEffect(() => {
    const canvas = overlay.current;
    if (!canvas) return;
    const context = canvas.getContext('2d');
    context.clearRect(0, 0, canvas.width, canvas.height);
    if (source !== 'virtual') return;
    context.font = '12px system-ui, sans-serif';
    const shown = result.detections.slice(0, 40), texts = shown.map(d => `${d.label} ${Math.round(d.score * 100)}%`);
    shown.forEach((d, index) => {
      const hue = (index * 47) % 360, { u0, v0, u1, v1 } = d.box;
      context.lineWidth = 2;
      context.setLineDash(d.score > 0.5 ? [] : [5, 4]);
      context.strokeStyle = `hsl(${hue} 85% 45%)`;
      context.strokeRect(u0, v0, u1 - u0, v1 - v0);
    });
    context.setLineDash([]);
    const widths = texts.map(text => context.measureText(text).width + 8);
    placeLabels(shown.map(d => d.box), widths, { width: canvas.width, height: canvas.height }).forEach((at, index) => {   // tags after the boxes, none over another (audit ROB-009)
      context.fillStyle = `hsl(${(index * 47) % 360} 85% 40%)`;
      context.fillRect(at.x, at.y, widths[index], 17);
      context.fillStyle = '#fff';
      context.fillText(texts[index], at.x + 4, at.y + 12);
    });
  }, [result, source]);

  // a real camera: a webcam stream or an MJPEG address, drawn into the same colour image
  useEffect(() => {
    if (source === 'virtual') return undefined;
    let stop = false, stream = null, frame = 0;
    const draw = () => {
      if (stop) return;
      const canvas = rgb.current, element = source === 'webcam' ? video.current : image.current;
      const width = source === 'webcam' ? element?.videoWidth : element?.naturalWidth, height = source === 'webcam' ? element?.videoHeight : element?.naturalHeight;
      if (canvas && width && height) {
        if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; overlay.current.width = width; overlay.current.height = height; }
        canvas.getContext('2d').drawImage(element, 0, 0, width, height);
      }
      frame = requestAnimationFrame(draw);
    };
    const start = async () => {
      setProblem('');
      if (source === 'webcam') {
        try {
          stream = await navigator.mediaDevices.getUserMedia({ video: deviceId ? { deviceId: { exact: deviceId } } : true, audio: false });
          if (stop) { stream.getTracks().forEach(track => track.stop()); return; }
          video.current.srcObject = stream;
          await video.current.play();
          setDevices((await navigator.mediaDevices.enumerateDevices()).filter(device => device.kind === 'videoinput'));
        } catch (failure) { setProblem(t('The webcam cannot be opened: {why}', { why: failure.message })); }
      }
      draw();
    };
    start();
    return () => { stop = true; cancelAnimationFrame(frame); stream?.getTracks().forEach(track => track.stop()); if (video.current) video.current.srcObject = null; };
  }, [source, deviceId]);

  const rows = result.detections;
  const info = result.k ? cameraInfo(mode, size, frameId) : null;
  const message = () => detection3DArray(rows.map(d => ({ ...d, centre: d.centre.map(v => round(v, 4)), size: d.size.map(v => round(v, 4)) })), frameId);
  const copy = async (value, what) => { try { await navigator.clipboard.writeText(JSON.stringify(value, null, 2)); setNote(t('{what} copied.', { what })); } catch { setNote(t('The clipboard is not available here.')); } };
  const saveFrame = async () => {
    try {
      const name = `${modelName || 'camera'}-${stamp()}`;
      saveBlob(await canvasBlob(rgb.current), `${name}-rgb.png`);
      if (source === 'virtual') {
        saveBlob(await canvasBlob(depthCanvas.current), `${name}-depth.png`);
        saveBlob(new Blob([JSON.stringify({ source: 'mock', model: modelName, camera: modeKey, pose, camera_info: info, detections: message() }, null, 2)], { type: 'application/json' }), `${name}.json`);
      }
      setNote(source === 'virtual' ? t('Saved the colour image, the depth image and the detections.') : t('Saved the colour image.'));
    } catch (failure) { setNote(t('Cannot save the frame: {why}', { why: failure.message })); }
  };
  const savePoints = () => {
    const held = depthImage.current;
    if (!held) return;
    const k = intrinsics(held.mode, held.size.width, held.size.height), colours = rgb.current.getContext('2d').getImageData(0, 0, held.size.width, held.size.height).data;
    saveBlob(new Blob([plyFromDepth(held.depth, k, 2, (u, v) => { const i = (v * held.size.width + u) * 4; return [colours[i], colours[i + 1], colours[i + 2]]; })], { type: 'text/plain' }), `${modelName || 'camera'}-${stamp()}.ply`);
    setNote(t('Saved the point cloud (PLY, optical frame, metres).'));
  };

  const move = (index, value, key) => setPose(old => ({ ...old, [key]: old[key].map((v, i) => (i === index ? value : v)) }));
  const look = (dx, dy) => setPose(old => {   // dragging turns the view: the scene follows the pointer
    const d = old.t.map((v, i) => v - old.p[i]), length = Math.hypot(...d) || 1;
    const azimuth = Math.atan2(d[1], d[0]) + dx * 0.004, elevation = Math.max(-Math.PI / 2, Math.min(Math.PI / 2, Math.asin(d[2] / length) + dy * 0.004));
    return { ...old, t: [old.p[0] + length * Math.cos(elevation) * Math.cos(azimuth), old.p[1] + length * Math.cos(elevation) * Math.sin(azimuth), old.p[2] + length * Math.sin(elevation)] };
  });
  const dolly = amount => setPose(old => {
    const d = old.t.map((v, i) => v - old.p[i]), length = Math.hypot(...d) || 1, unit = d.map(v => v / length);
    return { p: old.p.map((v, i) => v + unit[i] * amount), t: old.t.map((v, i) => v + unit[i] * amount) };
  });
  const sceneSize = Math.max(0.5, ...data.hi.map((v, k) => v - data.lo[k]).filter(Number.isFinite));
  const pointer = {
    onPointerDown: event => { if (source !== 'virtual') return; drag.current = { x: event.clientX, y: event.clientY }; event.currentTarget.setPointerCapture(event.pointerId); },
    onPointerMove: event => { if (!drag.current) return; look(event.clientX - drag.current.x, event.clientY - drag.current.y); drag.current = { x: event.clientX, y: event.clientY }; },
    onPointerUp: () => { drag.current = null; },
    onWheel: event => { if (source === 'virtual') dolly(-Math.sign(event.deltaY) * 0.04 * sceneSize); },
  };
  const status = problem ? { tone: 'bad', text: problem }
    : source === 'virtual' ? { tone: 'good', text: data.empty ? t('The open model has no solids to look at') : t(rows.length === 1 ? 'Virtual {camera}: {n} part in view' : 'Virtual {camera}: {n} parts in view', { camera: mode.label.split(' · ')[0], n: rows.length }) }
    : { tone: 'idle', text: source === 'webcam' ? t('Webcam: pictures only, a real depth stream needs the ROS bridge') : t('Stream: pictures only') };

  return <div className="twin camera-vision">
    <div className="twin-bar">
      <div className="twin-source" role="group" aria-label={t('Camera source')}>
        {SOURCES.map(([id, label, Icon]) => <button key={id} type="button" className={source === id ? 'active' : ''} onClick={() => setSource(id)}><Icon size={14} /> {label}</button>)}
      </div>
      {source === 'virtual' && <label>{t('Mode')} <select value={modeKey} onChange={event => setModeKey(event.target.value)}>{Object.entries(CAMERAS).map(([id, row]) => <option key={id} value={id}>{row.label}</option>)}</select></label>}
      {source === 'webcam' && <label>{t('Device')} <select value={deviceId} onChange={event => setDeviceId(event.target.value)}><option value="">{t('Default')}</option>{devices.map(device => <option key={device.deviceId} value={device.deviceId}>{device.label || t('Camera')}</option>)}</select></label>}
      {source === 'stream' && <input value={streamUrl} onChange={event => { setStreamUrl(event.target.value); try { localStorage.setItem('mt-camera-stream', event.target.value); } catch { /* private window */ } }} placeholder="MJPEG address, e.g. http://192.168.0.20:8080/stream" aria-label={t('Stream address')} spellCheck="false" />}
      <button type="button" onClick={saveFrame}><Download size={14} /> {t('Save frame')}</button>
      <span className={`twin-status ${status.tone}`}><Circle size={9} fill="currentColor" /> {status.text}</span>
    </div>
    <div className="twin-body">
      <div className="camera-panes">
        <figure>
          <figcaption>{t('Colour')}</figcaption>
          <div className={`camera-frame ${source === 'virtual' ? 'draggable' : ''}`} {...pointer} style={{ aspectRatio: `${source === 'virtual' ? size.width : rgb.current?.width || 16} / ${source === 'virtual' ? size.height : rgb.current?.height || 9}` }}>
            <canvas ref={rgb} width={size.width} height={size.height} aria-label={t('Colour image')} />
            <canvas ref={overlay} width={size.width} height={size.height} className="camera-overlay" aria-hidden="true" />
          </div>
          {source === 'virtual' && <small><InfoTip about={t('the picture')}>{t('Drag to look around, scroll to move forward and back.')}</InfoTip></small>}
        </figure>
        <figure>
          <figcaption>{t('Depth')} {source === 'virtual' && <span>{t('· blue near, red far')}{result.span ? ` (${round(result.span[0], 2)} to ${round(result.span[1], 2)} m)` : ''} · {t('{percent}% measured', { percent: Math.round(result.valid * 100) })}</span>}</figcaption>
          <div className="camera-frame" style={{ aspectRatio: `${size.width} / ${size.height}` }}>
            <canvas ref={depthCanvas} width={size.width} height={size.height} aria-label={t('Depth image')} style={{ visibility: source === 'virtual' ? 'visible' : 'hidden' }} />
            {source !== 'virtual' && <p className="camera-placeholder">{t('No depth from this source. Use the virtual camera, or bring in the RealSense depth stream over the ROS bridge.')}</p>}
          </div>
        </figure>
        <video ref={video} muted playsInline className="camera-hidden" />
        {source === 'stream' && streamUrl && <img ref={image} src={streamUrl} crossOrigin="anonymous" alt="" className="camera-hidden" onError={() => setProblem(t('The stream cannot be loaded (address, or the server does not allow this page to read it).'))} onLoad={() => setProblem('')} />}
      </div>
      <aside className="twin-panel">
        {source === 'virtual' && <>
          <section>
            <h3>{t('Camera pose')}</h3>
            <p className="camera-hint">{t('Metres, Z up')} <InfoTip about={t('the camera pose')}>{t('Metres in the model\'s frame (Z up). The picture looks from the position toward the target.')}</InfoTip></p>
            {[['Position', 'p'], ['Target', 't']].map(([title, key]) => <div className="camera-xyz" key={key}><span>{title}</span>{[0, 1, 2].map(i => <NumberInput key={i} step="0.01" value={round(pose[key][i], 4)} aria-label={`${title} ${'XYZ'[i]}`} onNumber={value => move(i, value, key)} />)}</div>)}
            <div className="twin-record">
              <button type="button" onClick={() => setPose(startingPose(data))}><Scan size={14} /> {t('Reset')}</button>
              <button type="button" onClick={() => setPose(old => ({ ...old, t: [old.p[0], old.p[1], old.p[2] - 1] }))}>{t('Look down')}</button>
              <label className="camera-check"><input type="checkbox" checked={noise} onChange={event => setNoise(event.target.checked)} /> {t('Sensor noise')}</label>
            </div>
          </section>
          <section>
            <h3>{t('Intrinsics (CameraInfo)')}</h3>
            {result.k && <dl>
              <dt>{t('Image')}</dt><dd>{result.k.width} × {result.k.height}</dd>
              <dt>{t('Focal length')}</dt><dd>fx {round(result.k.fx, 1)} · fy {round(result.k.fy, 1)} px</dd>
              <dt>{t('Centre')}</dt><dd>cx {round(result.k.cx, 1)} · cy {round(result.k.cy, 1)} px</dd>
              <dt>{t('Field of view')}</dt><dd>{mode.hfov}° × {mode.vfov}°</dd>
              <dt>{t('Depth range')}</dt><dd>{t('{minRange} to {maxRange} m', { minRange: mode.minRange, maxRange: mode.maxRange })}</dd>
            </dl>}
            <label className="camera-line"><span>{t('Frame id')}</span><input value={frameId} onChange={event => setFrameId(event.target.value)} spellCheck="false" /></label>
            <div className="twin-record"><button type="button" onClick={() => info && copy(info, 'CameraInfo')}><Copy size={14} /> {t('Copy CameraInfo')}</button></div>
          </section>
          <section>
            <h3>{t('Parts in view ({n})', { n: rows.length })} <InfoTip about={t('the virtual camera')}>{t('The virtual camera simulates the open model. The parts it reports are the ground truth a detector is scored against.')}</InfoTip></h3>
            <label className="camera-line"><span>{t('Only parts named')}</span><input value={filter} onChange={event => setFilter(event.target.value)} placeholder={t('all, or e.g. slide, tray')} spellCheck="false" /></label>
            <div className="camera-detections">
              {rows.length === 0 && <small>{data.empty ? t('Open a model with solids.') : t('Nothing in front of the camera. Move or turn it.')}</small>}
              {rows.slice(0, 30).map(d => <div key={d.label} className="camera-detection">
                <b>{d.label}</b><span>{Math.round(d.score * 100)}%</span>
                <small>x {round(d.centre[0], 3)} · y {round(d.centre[1], 3)} · z {round(d.centre[2], 3)} m</small>
              </div>)}
            </div>
            <div className="twin-record">
              <button type="button" onClick={() => copy(message(), 'Detection3DArray')} disabled={!rows.length}><Copy size={14} /> {t('Copy Detection3DArray')}</button>
              <button type="button" onClick={savePoints} disabled={!depthImage.current}><Download size={14} /> {t('Point cloud')}</button>
            </div>
          </section>
        </>}
        {source !== 'virtual' && <section>
          <h3>{source === 'webcam' ? t('Webcam') : t('Stream')} <InfoTip about={t('this source')}>{source === 'webcam' ? t('A RealSense appears here as its colour camera. The browser asks for permission to use the camera.') : t('An MJPEG address of a camera on the network, for example a Jetson serving the RealSense colour image.')} {t('Detection and depth need the virtual camera or the vision pipeline (ROS bridge, planned).')}</InfoTip></h3>
          <div className="twin-record"><button type="button" onClick={saveFrame}><Download size={14} /> {t('Save frame')}</button></div>
        </section>}
        {note && <p className="twin-note">{note}</p>}
      </aside>
    </div>
  </div>;
}
